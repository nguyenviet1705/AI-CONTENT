"""Shared helpers & deterministic CPU fixtures for colab_factory/tests (T01-T03)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

FACTORY_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = FACTORY_ROOT.parent
if str(FACTORY_ROOT) not in sys.path:
    sys.path.insert(0, str(FACTORY_ROOT))

# Ensure WinGet FFmpeg is discoverable on Windows if not already on PATH
_WINGET_LINKS = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links"
if not shutil.which("ffmpeg") and (_WINGET_LINKS / "ffmpeg.exe").exists():
    os.environ["PATH"] = f"{_WINGET_LINKS}{os.pathsep}{os.environ.get('PATH', '')}"

# Provide no-op IPython.display stub only when running CPU tests without IPython installed
try:
    import IPython.display  # type: ignore  # noqa: F401
except ImportError:
    import types
    _ipy = types.ModuleType("IPython")
    _disp = types.ModuleType("IPython.display")
    _disp.Image = lambda *a, **kw: None
    _disp.Audio = lambda *a, **kw: None
    _disp.display = lambda *a, **kw: None
    _ipy.display = _disp
    sys.modules["IPython"] = _ipy
    sys.modules["IPython.display"] = _disp


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def make_tone_wav(path: Path, seconds: float = 2.0, freq: float = 260.0, sr: int = 48000, channels: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    t = np.arange(int(round(seconds * sr)), dtype=np.float32) / sr
    sig = (0.20 * np.sin(2.0 * np.pi * freq * t)).astype(np.float32)
    if channels == 2:
        sig = np.column_stack([sig, sig])
    sf.write(str(path), sig, sr, subtype="PCM_16")
    return path


def make_test_png(path: Path, color: Tuple[int, int, int] = (30, 50, 75), size: Tuple[int, int] = (640, 360), label: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, color)
    if label:
        draw = ImageDraw.Draw(img)
        draw.rectangle((20, 20, size[0] - 20, size[1] - 20), outline=(120, 180, 200), width=3)
        draw.text((40, size[1] - 60), label, fill=(255, 255, 255))
    img.save(str(path))
    return path


def make_test_mp4(path: Path, seconds: float = 2.5, color: Tuple[int, int, int] = (30, 50, 75), with_audio: bool = True, freq: float = 440.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    png = path.with_suffix(".src.png")
    make_test_png(png, color=color, label=f"SRC {color[0]}")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", "24", "-i", str(png),
    ]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate=48000"]
    cmd += [
        "-t", f"{seconds:.3f}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
    ]
    if with_audio:
        cmd += ["-c:a", "aac", "-b:a", "128k"]
    else:
        cmd += ["-an"]
    cmd += ["-movflags", "+faststart", str(path)]
    subprocess.run(cmd, check=True, capture_output=True)
    png.unlink(missing_ok=True)
    return path


def full_decode_ok(path: Path) -> Tuple[bool, str]:
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return proc.returncode == 0, proc.stderr.strip()


_CACHED_STARTER_ASSETS: Optional[Path] = None


def init_test_workspace(tmp_path: Path) -> Path:
    global _CACHED_STARTER_ASSETS
    import tempfile
    from studio_core.colab_env import setup_workspace
    from studio_core.starter_audio import ensure_starter_audio_pack

    ws_dir = tmp_path / "ws"
    ws_dir.mkdir(parents=True, exist_ok=True)
    ws = setup_workspace(str(ws_dir), mount_drive=False)
    shutil.copytree(FACTORY_ROOT / "assets" / "fonts", ws / "assets" / "fonts", dirs_exist_ok=True)
    shutil.copy2(REPO_ROOT / "studio" / "02_playbook.md", ws / "studio" / "02_playbook.md")
    if _CACHED_STARTER_ASSETS is None or not _CACHED_STARTER_ASSETS.exists():
        cache_root = Path(tempfile.mkdtemp(prefix="ai_studio_starter_cache_"))
        ensure_starter_audio_pack(cache_root)
        _CACHED_STARTER_ASSETS = cache_root / "assets"
    shutil.copytree(_CACHED_STARTER_ASSETS, ws / "assets", dirs_exist_ok=True)
    voice_sample = ws / "assets" / "voice_samples" / "giong-ai-chuan.mp3"
    voice_sample.parent.mkdir(parents=True, exist_ok=True)
    voice_sample.write_bytes(b"fixed voice fixture for mocked VieNeu")
    return ws


class CountingMockTTS:
    """Deterministic fast TTS mock that changes frequency by voice+text hash and counts calls."""

    calls: List[Tuple[str, str]] = []

    def __init__(self, **kwargs) -> None:
        self.sample_rate = 48000

    def resolve_voice(self, voice: str, *_args):
        return voice, None

    def synth_batch_to_files(self, items, voice="Quang Sơn", ref_audio=None, skip_existing=True):
        out_paths = []
        for text, out_path in items:
            out_path = Path(out_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if skip_existing and out_path.exists() and out_path.stat().st_size > 1000:
                out_paths.append(out_path)
                continue
            CountingMockTTS.calls.append((voice, text))
            digest = int(hashlib.sha256(f"{voice}|{text}".encode("utf-8")).hexdigest()[:6], 16)
            freq = 180.0 + (digest % 340)
            dur = max(0.55, min(2.0, len(text.split()) * 0.12))
            make_tone_wav(out_path, seconds=dur, freq=freq)
            out_paths.append(out_path)
        return out_paths

    def close(self) -> None:
        pass


def load_notebook_cells(nb_glob: str) -> Tuple[Path, List[dict]]:
    nb_path = next(iter(sorted((FACTORY_ROOT / "notebooks").glob(nb_glob))))
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    return nb_path, nb["cells"]


def find_cell_by_title(cells: List[dict], title_substring: str) -> str:
    for cell in cells:
        if cell.get("cell_type") != "code":
            continue
        src = "".join(cell.get("source", []))
        first_line = src.splitlines()[0] if src.splitlines() else ""
        if title_substring.lower() in first_line.lower():
            return src
    raise KeyError(f"Cannot find code cell with title containing: {title_substring!r}")


def exec_notebook_cell(
    nb_glob: str,
    title_substring: str,
    env: Dict[str, object],
    substitutions: Optional[Dict[str, str]] = None,
) -> None:
    nb_path, cells = load_notebook_cells(nb_glob)
    code = find_cell_by_title(cells, title_substring)
    for old, new in (substitutions or {}).items():
        assert code.count(old) == 1, f"{nb_path.name} ({title_substring}): expected 1 occurrence of {old!r}"
        code = code.replace(old, new)
    exec(compile(code, f"{nb_path.name}::{title_substring}", "exec"), env)
