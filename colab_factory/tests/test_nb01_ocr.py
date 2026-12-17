from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from studio_core import subtitle_ocr


def _run_ocr_case(candidates, speech, transcribe):
    audio = np.zeros(10 * 16000, dtype=np.float32)
    model_loads = []

    def with_whisper(process):
        model_loads.append(True)
        return process(object())

    with (
        patch.object(subtitle_ocr, "_load_ocr", return_value=object()),
        patch.object(subtitle_ocr, "_subtitle_frames", return_value=(x for x in ())),
        patch.object(subtitle_ocr, "_caption_candidates", return_value=(candidates, 3)),
        patch.object(subtitle_ocr, "_speech_regions", return_value=speech),
    ):
        cues, stats = subtitle_ocr.recognize_ocr_first(
            Path("episode.mp4"), audio, 0.70, 0.98, with_whisper, transcribe,
        )
    return cues, stats, model_loads


def test_reuse_static_caption_frames():
    frames = [np.zeros((24, 48), dtype=np.uint8)] * 4 + [
        np.tile(np.array([0, 0, 0, 255, 255, 255], dtype=np.uint8), (24, 8)),
    ] * 4
    observed = iter(("第一句", "第二句"))
    cues, reads = subtitle_ocr._caption_candidates(iter(frames), lambda frame: next(observed), 2.0)
    assert reads == 2
    assert [(cue["start"], cue["end"], cue["text"]) for cue in cues] == [
        (0.0, 1.0, "第一句"), (1.0, 2.0, "第二句"),
    ]


def test_complete_captions_do_not_load_whisper():
    candidates = [{"start": 1.0, "end": 3.0, "text": "画面字幕"}]
    cues, stats, loads = _run_ocr_case(candidates, [(1.1, 2.95)], None)
    assert cues == [{**candidates[0], "id": 1}]
    assert stats["ocr_cues"] == 1 and stats["whisper_audio_sec"] == 0
    assert not loads


def test_whisper_reads_only_gap_and_excludes_context_overlap():
    captions = [
        {"start": 0.0, "end": 2.0, "text": "前字幕"},
        {"start": 3.0, "end": 4.0, "text": "后字幕"},
    ]
    calls = []

    def transcribe(model, samples):
        calls.append(len(samples) / 16000)
        raw = [
            SimpleNamespace(word="前字幕", start=0.02, end=0.20),
            SimpleNamespace(word="中间这句", start=0.36, end=0.98),
            SimpleNamespace(word="后字幕", start=1.31, end=1.48),
        ]
        return iter([SimpleNamespace(text="前字幕中间这句后字幕", start=0.02, end=1.48, words=raw)])

    cues, stats, loads = _run_ocr_case(captions, [(0.05, 3.95)], transcribe)
    assert calls == [1.5] and len(loads) == 1
    assert [cue["text"] for cue in cues] == ["前字幕", "中间这句", "后字幕"]
    assert (cues[1]["start"], cues[1]["end"]) == (2.11, 2.73)
    assert stats["whisper_audio_sec"] == 1.5 and not stats["full_whisper_fallback"]


def test_no_usable_captions_falls_back_to_one_whisper_pass():
    calls = []

    def transcribe(model, samples):
        calls.append(len(samples) / 16000)
        return iter([SimpleNamespace(text="全段识别", start=1.0, end=2.0, words=[])])

    cues, stats, loads = _run_ocr_case([], [(1.0, 2.0)], transcribe)
    assert calls == [10.0] and len(loads) == 1
    assert cues[0]["text"] == "全段识别"
    assert stats["full_whisper_fallback"]
