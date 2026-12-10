"""Nemotron-3 speaker turns and their alignment to NB01 subtitle cues."""

import math
import os
import platform
import shutil
import subprocess
import tarfile
import tempfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

from .checkpoint import hash_file
from .colab_env import staged_output


NEMOTRON_MODEL = "Nemotron-3-Diarization.q8_0.gguf"
_MODEL_REVISION = "52a432672732425e4c19765b9fec9b5810e6f4ba"
_MODEL_SHA256 = "08456d9e22cd9a323c0364d98375f3746d6e68507ebb705cd46438c534c7a3a1"
_MODEL_SIZE = 107012128
_CLI_VERSION = "0.3.1"
NEMOTRON_PROFILE = f"{_MODEL_REVISION}/nemo-speech-{_CLI_VERSION}/v3-offline"
_RELEASES = {
    "Linux": ("linux-x86_64-cpu.tar.gz", "3613e32436ed8a760b6faafdb70121c53fe2a39341df33182fd946685d712e68"),
    "Windows": ("windows-x86_64-cpu.zip", "18b422adc6866fcc0778c6505a5ea0bd5d4e10e4916cde6b8687b63ac25ae3c8"),
}


def _download_verified(url: str, destination: Path, sha256: str) -> None:
    with staged_output(destination, kind="file") as staged:
        with urlopen(url, timeout=60) as response, staged.open("wb") as stream:
            shutil.copyfileobj(response, stream)
        if hash_file(staged) != sha256:
            raise RuntimeError(f"SHA-256 không khớp khi tải {destination.name}.")


def _resolve_model(workspace: Path) -> Path:
    cache = workspace / "assets" / "models" / "nemotron3" / _MODEL_REVISION
    local = workspace / "Nemotron-3-Diarization" / NEMOTRON_MODEL
    cached = cache / NEMOTRON_MODEL
    for candidate in (local, cached):
        if candidate.is_file() and candidate.stat().st_size == _MODEL_SIZE and hash_file(candidate) == _MODEL_SHA256:
            return candidate
    cache.mkdir(parents=True, exist_ok=True)
    _download_verified(
        f"https://huggingface.co/nvidia/Nemotron-3-Diarization/resolve/{_MODEL_REVISION}/{NEMOTRON_MODEL}",
        cached,
        _MODEL_SHA256,
    )
    return cached


def _resolve_cli() -> Path:
    system = platform.system()
    if system not in _RELEASES or platform.machine().lower() not in {"x86_64", "amd64"}:
        installed = shutil.which("nemo-speech")
        if installed:
            return Path(installed)
        raise RuntimeError("Cần nemo-speech trong PATH trên hệ điều hành/kiến trúc này.")

    suffix, sha256 = _RELEASES[system]
    archive_name = f"nemo-speech-{_CLI_VERSION}-{suffix}"
    executable = "nemo-speech.exe" if system == "Windows" else "nemo-speech"
    install_dir = Path(tempfile.gettempdir()) / f"nb01-{archive_name.removesuffix('.tar.gz').removesuffix('.zip')}"
    cli = next(install_dir.rglob(executable), None)
    if cli:
        return cli

    url = f"https://github.com/NVIDIA/NeMo-Speech.cpp/releases/download/v{_CLI_VERSION}/{archive_name}"
    with tempfile.TemporaryDirectory(prefix="nb01-nemo-speech-", dir=install_dir.parent) as work_dir:
        work = Path(work_dir)
        archive_path = work / archive_name
        _download_verified(url, archive_path, sha256)
        extracted = work / "release"
        extracted.mkdir()
        if system == "Windows":
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(extracted)
        else:
            with tarfile.open(archive_path) as archive:
                archive.extractall(extracted, filter="data")
        if not next(extracted.rglob(executable), None):
            raise RuntimeError(f"Không tìm thấy {executable} trong gói NeMo Speech.")
        try:
            os.rename(extracted, install_dir)
        except OSError:
            if not install_dir.is_dir():
                raise
        cli = next(install_dir.rglob(executable), None)
        if cli is None:
            raise RuntimeError(f"Không tìm thấy {executable} trong {install_dir}.")
        return cli


def _read_rttm(path: Path) -> list[tuple[float, float, str]]:
    """Normalize raw RTTM labels by order of first appearance in this film."""
    turns = []
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if not fields or line.lstrip().startswith("#"):
            continue
        if len(fields) < 9 or fields[0] != "SPEAKER":
            raise ValueError(f"Dòng RTTM không hợp lệ: {line}")
        start, duration = map(float, fields[3:5])
        if not (math.isfinite(start) and math.isfinite(duration) and start >= 0 and duration > 0):
            raise ValueError(f"Mốc RTTM không hợp lệ: {line}")
        turns.append((start, start + duration, fields[7]))

    labels: dict[str, str] = {}
    result = []
    for start, end, raw_label in sorted(turns):
        speaker = labels.setdefault(raw_label, f"SPEAKER_{len(labels):02d}")
        result.append((start, end, speaker))
    return result


def diarize_nemotron3(audio_path: Path, workspace: Path, temp_dir: Path) -> list[tuple[float, float, str]]:
    """Run one stateful CPU pass over the film with the local or pinned NVIDIA model."""
    cli = _resolve_cli()
    model = _resolve_model(workspace)
    rttm = temp_dir / "nemotron3.rttm"
    # v3-offline retains a speaker cache through the whole file, including long recordings.
    command = [
        str(cli), "diarize", str(audio_path.resolve()), "--model", str(model.resolve()),
        "--device", "cpu", "--preset", "v3-offline", "--format", "rttm", "--output", str(rttm.resolve()),
    ]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"NeMo Speech lỗi ({result.returncode}): {(result.stderr or result.stdout)[-2000:]}")
    return _read_rttm(rttm)


def assign_speaker_turns(segments: list[dict], turns: list[tuple[float, float, str]]) -> list[dict]:
    """Match subtitle intervals to speaker activity without forcing a role on mixed cues."""
    turns = sorted(turns)
    active = []
    next_turn = 0
    attributed = [dict(segment) for segment in segments]
    for segment in sorted(attributed, key=lambda item: item["start"]):
        start, end = float(segment["start"]), float(segment["end"])
        duration = end - start
        active = [turn for turn in active if turn[1] > start]
        while next_turn < len(turns) and turns[next_turn][0] < end:
            turn = turns[next_turn]
            if turn[1] > start:
                active.append(turn)
            next_turn += 1

        coverage: dict[str, float] = {}
        last_end: dict[str, float] = {}
        for turn_start, turn_end, speaker in active:
            left = max(start, turn_start, last_end.get(speaker, start))
            right = min(end, turn_end)
            if right > left:
                coverage[speaker] = coverage.get(speaker, 0.0) + right - left
                last_end[speaker] = right

        # Ignore small boundary spill while retaining short interruptions inside longer cues.
        candidates = sorted(
            (speaker for speaker, seconds in coverage.items() if seconds >= min(0.2, duration * 0.25)),
            key=lambda speaker: (-coverage[speaker], speaker),
        )
        if len(candidates) > 1:
            segment.update(speaker_status="ambiguous", speaker_ids=candidates)
        elif candidates and coverage[candidates[0]] >= duration * 0.5:
            segment.update(speaker_status="single", speaker_ids=candidates)
        else:
            segment.update(speaker_status="unknown", speaker_ids=candidates)
    return attributed
