"""Experimental hard-subtitle OCR with Whisper only in uncovered speech."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from .asr_aligner import extract_whisper_word_refined_segments

_FPS = 4
_WIDTH, _HEIGHT = 960, 192
_SR = 16000
_HANZI = re.compile(r"[\u3400-\u9fff]")


def remake_trial_dir(source_dir: Path, ocr_first: bool, trial_name: str) -> Path:
    """Keep an experiment's outputs and checkpoints separate from production."""
    name = trial_name.strip()
    if name:
        if not re.fullmatch(r"[\w-]+", name):
            raise ValueError("TRIAL_NAME chỉ dùng chữ, số, dấu gạch ngang và gạch dưới.")
        mode = "ocr" if ocr_first else "whisper"
        return source_dir / "_trials" / f"{name}_{mode}"
    return source_dir / "_ocr" if ocr_first else source_dir


@lru_cache(maxsize=1)
def _load_ocr():
    missing = [name for name in ("rapidocr", "onnxruntime") if importlib.util.find_spec(name) is None]
    if missing:
        print("📦 Cài RapidOCR và ONNX Runtime cho chế độ OCR thử nghiệm.")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *missing], check=True)
        importlib.invalidate_caches()
    from rapidocr import RapidOCR

    return RapidOCR()


def _subtitle_frames(video: Path, top: float, bottom: float):
    crop = f"crop=iw:trunc(ih*{bottom - top:.4f}/2)*2:0:trunc(ih*{top:.4f}/2)*2"
    filters = (
        f"setpts=PTS-STARTPTS,fps={_FPS},{crop},"
        f"scale={_WIDTH}:{_HEIGHT}:force_original_aspect_ratio=decrease,"
        f"pad={_WIDTH}:{_HEIGHT}:(ow-iw)/2:(oh-ih)/2,format=gray"
    )
    cmd = [
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-threads", "2",
        "-i", str(video), "-map", "0:v:0", "-an", "-filter_threads", "1", "-vf", filters,
        "-c:v", "rawvideo", "-threads", "1", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1",
    ]
    frame_size = _WIDTH * _HEIGHT
    with tempfile.TemporaryFile() as stderr, subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=stderr,
    ) as process:
        assert process.stdout is not None
        try:
            while data := process.stdout.read(frame_size):
                if len(data) != frame_size:
                    raise RuntimeError("FFmpeg trả về khung OCR chưa đủ dữ liệu.")
                yield np.frombuffer(data, dtype=np.uint8).reshape((_HEIGHT, _WIDTH))
            if process.wait() != 0:
                stderr.seek(0)
                raise RuntimeError(f"FFmpeg đọc vùng phụ đề thất bại: {stderr.read().decode(errors='replace').strip()}")
        finally:
            if process.poll() is None:
                process.kill()


def _read_frame(engine, frame) -> str:
    result = engine(np.repeat(frame[:, :, None], 3, axis=2))
    if result is None or result.txts is None or result.scores is None:
        return ""
    if len(result.txts) != len(result.scores):
        return ""
    text = " ".join(line.strip() for line in result.txts if line.strip())
    if not _HANZI.search(text) or not all(float(score) >= 0.82 for score in result.scores):
        return ""
    return text


def _caption_candidates(frames, read_frame, duration: float) -> tuple[list[dict], int]:
    """Reuse stable crops and verify again periodically through a long display."""
    cues = []
    previous_signature = None
    text = ""
    active = ""
    start = 0.0
    last_read = -_FPS
    reads = 0

    def finish(end):
        end = min(end, duration)
        if active and 2 / _FPS <= end - start <= 12.0:
            cues.append({"start": start, "end": end, "text": active})

    for i, frame in enumerate(frames):
        timestamp = i / _FPS
        if timestamp >= duration:
            break
        sample = frame[::3, ::3].astype(np.int16)
        signature = np.abs(np.diff(sample, axis=1)) > 32
        if (
            previous_signature is None
            or np.mean(signature != previous_signature) > 0.014
            or i - last_read >= _FPS
        ):
            text = read_frame(frame)
            previous_signature, last_read = signature, i
            reads += 1
        if "".join(text.split()) != "".join(active.split()):
            finish(timestamp)
            active, start = text, timestamp
    if last_read >= 0:
        finish(min(duration, (i + 1) / _FPS))
    return cues, reads


def _speech_regions(audio: np.ndarray) -> list[tuple[float, float]]:
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    vad = VadOptions(
        threshold=0.38, min_speech_duration_ms=120, min_silence_duration_ms=300, speech_pad_ms=100,
    )
    return [(chunk["start"] / _SR, chunk["end"] / _SR) for chunk in get_speech_timestamps(audio, vad)]


def _missing_speech(speech: list[tuple[float, float]], captions: list[dict]) -> list[tuple[float, float]]:
    windows = []
    for start, end in speech:
        cursor = start
        for caption in captions:
            if caption["end"] <= cursor:
                continue
            if caption["start"] >= end:
                break
            if caption["start"] - cursor >= 0.35:
                windows.append((cursor, caption["start"]))
            cursor = max(cursor, caption["end"])
        if end - cursor >= 0.35:
            windows.append((cursor, end))
    return windows


def _recognize_gaps(model, audio: np.ndarray, windows, transcribe_words) -> tuple[list[dict], int]:
    filled = []
    processed_samples = 0
    duration = len(audio) / _SR
    for start, end in windows:
        sample_start = max(0, round((start - 0.25) * _SR))
        sample_end = min(len(audio), round((end + 0.25) * _SR))
        offset = sample_start / _SR
        processed_samples += sample_end - sample_start
        raw_cues = []
        for raw in transcribe_words(model, audio[sample_start:sample_end]):
            words = getattr(raw, "words", None) or ()
            if words:
                retained = [
                    w for w in words if start <= offset + (w.start + w.end) / 2 < end
                ]
                if retained:
                    raw_cues.append(SimpleNamespace(
                        start=retained[0].start, end=retained[-1].end,
                        text="".join(w.word for w in retained), words=retained,
                    ))
            elif offset + raw.start >= start and offset + raw.end <= end:
                raw_cues.append(raw)
        for cue in extract_whisper_word_refined_segments(raw_cues):
            cue["start"] = round(max(start, offset + cue["start"]), 3)
            cue["end"] = round(min(end, duration, offset + cue["end"]), 3)
            if cue["end"] > cue["start"]:
                filled.append(cue)
    return filled, processed_samples


def recognize_ocr_first(video: Path, audio: np.ndarray, top: float, bottom: float, with_whisper, transcribe_words):
    """Return transcript cues and timings for the optional OCR-first workflow."""
    if not 0.0 <= top < bottom <= 1.0 or bottom - top < 0.05:
        raise ValueError("Vùng OCR cần cao ít nhất 5% khung hình, với mốc trên nhỏ hơn mốc dưới.")
    duration = len(audio) / _SR
    started = perf_counter()
    engine = _load_ocr()
    frames = _subtitle_frames(video, top, bottom)
    try:
        candidates, reads = _caption_candidates(frames, lambda frame: _read_frame(engine, frame), duration)
    finally:
        frames.close()
    ocr_sec = perf_counter() - started

    started = perf_counter()
    speech = _speech_regions(audio)
    captions = [
        cue for cue in candidates
        if any(min(end, cue["end"]) - max(start, cue["start"]) >= 0.12 for start, end in speech)
    ]
    windows = _missing_speech(speech, captions)
    vad_sec = perf_counter() - started

    started = perf_counter()
    fallback = not captions
    processed_samples = 0
    if fallback:
        print("⚠️ OCR chưa có phụ đề đủ tin cậy. Dùng Whisper toàn tập cho video này.")
        filled = with_whisper(
            lambda model: extract_whisper_word_refined_segments(transcribe_words(model, audio))
        )
        processed_samples = len(audio)
    elif windows:
        print(f"🎙️ Whisper bổ sung {len(windows)} vùng có tiếng nói chưa có phụ đề.")
        filled, processed_samples = with_whisper(lambda model: _recognize_gaps(model, audio, windows, transcribe_words))
    else:
        filled = []

    combined = sorted([*captions, *filled], key=lambda cue: (cue["start"], cue["end"]))
    uncovered = _missing_speech(speech, combined)
    if uncovered:
        print(f"⚠️ Còn {len(uncovered)} khoảng VAD phát hiện tiếng nói chưa có phụ đề. Nên nghe lại trước khi dịch.")
    stats = {
        "ocr_sec": round(ocr_sec, 2),
        "vad_sec": round(vad_sec, 2),
        "whisper_sec": round(perf_counter() - started, 2) if fallback or windows else 0.0,
        "ocr_reads": reads,
        "ocr_cues": len(captions),
        "whisper_cues": len(filled),
        "whisper_audio_sec": round(processed_samples / _SR, 2),
        "uncovered_speech_regions": uncovered,
        "full_whisper_fallback": fallback,
    }
    return [{**cue, "id": i} for i, cue in enumerate(combined, 1)], stats
