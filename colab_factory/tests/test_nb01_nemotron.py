import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

from conftest import CountingMockTTS, exec_notebook_cell, make_test_mp4
from studio_core import gpt_bridge, speaker_diarization, tts_vieneu
from studio_core.colab_env import setup_workspace
from studio_core.gpt_bridge import export_remake_translation_prompts, merge_micro_zh_segments
from studio_core.script_parser import fmt_srt_time


def test_speaker_turns_keep_mixed_cues_and_carry_ids_between_prompt_parts(tmp_path):
    rttm = tmp_path / "film.rttm"
    rttm.write_text(
        "SPEAKER film 1 1.200 1.800 <NA> <NA> voice_a <NA> <NA>\n"
        "SPEAKER film 1 0.000 1.400 <NA> <NA> voice_b <NA> <NA>\n",
        encoding="utf-8",
    )
    turns = speaker_diarization._read_rttm(rttm)
    assert [turn[2] for turn in turns] == ["SPEAKER_00", "SPEAKER_01"]
    boundaries = [(0.0, 0.4), (0.42, 1.05), (1.05, 1.6), (1.65, 2.1), (2.2, 2.7), (3.4, 4.0)]
    raw = [dict(id=i, start=start, end=end, text="说话。") for i, (start, end) in enumerate(boundaries, 1)]
    attributed = speaker_diarization.assign_speaker_turns(raw, turns)
    assert [cue["speaker_status"] for cue in attributed] == ["single", "single", "ambiguous", "single", "single", "unknown"]
    merged = merge_micro_zh_segments(attributed, require_same_speaker=True)
    assert [(cue["start"], cue["end"]) for cue in merged] == [(0.0, 1.05), (1.05, 1.6), (1.65, 2.7), (3.4, 4.0)]

    tail = [{**merged[0], "id": i, "start": i + 2, "end": i + 3} for i in range(5, 22)]
    first, second = export_remake_translation_prompts(merged + tail, tmp_path, chunk_size=20, multi_speaker=True)
    first_prompt = first.read_text(encoding="utf-8")
    second_prompt = second.read_text(encoding="utf-8")
    assert "CẦN RÀ VAI: nhiều người trong block" in first_prompt
    assert "CẦN RÀ VAI: chưa xác định người nói" in first_prompt
    assert "RÀ SOÁT VAI TRƯỚC KHI XUẤT SRT" in first_prompt
    assert "#20 [00:00:22,000] [Nemotron SPEAKER_00]" in second_prompt

    raw_tail = [dict(id=cue["id"], start=cue["start"], end=cue["end"], text=cue["text"]) for cue in tail]
    first, second = export_remake_translation_prompts(
        raw[:4] + raw_tail, tmp_path, chunk_size=20, multi_speaker=True, two_voice_only=True,
        voice_hints={1: "giọng trầm/Nam ~125Hz", 20: "giọng cao/Nữ ~235Hz"},
    )
    first_prompt = first.read_text(encoding="utf-8")
    second_prompt = second.read_text(encoding="utf-8")
    assert "CHẾ ĐỘ HAI GIỌNG NAM/NỮ" in first_prompt
    assert "Đoạn dài bất thường:" in first_prompt
    assert "[NAM1]" in first_prompt and "[NU1]" in first_prompt
    assert "[NAM_TRE]" not in first_prompt and "[CAST_NAM1:" not in first_prompt
    assert "Bảng vai:" not in first_prompt
    assert "giọng trầm/Nam ~125Hz" in first_prompt
    assert "giọng cao/Nữ ~235Hz" in second_prompt


def test_nb01_skips_speaker_analysis_and_uses_fixed_voice(tmp_path):
    root = setup_workspace(tmp_path, mount_drive=False)
    sample = root / "assets" / "voice_samples" / "giong-ai-chuan.mp3"
    sample.write_bytes(b"fixed voice fixture for mocked VieNeu")
    env = {"ROOT": root, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01_China*.ipynb", "Cấu hình Job Remake", env)
    assert env["FIXED_VOICE_NAME"] == sample.name
    env["USE_DEMUCS_FOR_CLEAN_ASR"] = False
    job = env["JOB_DIR"]
    utterances = [SimpleNamespace(start=i + 0.1, end=i + 0.9, text="你好。") for i in range(4)]
    roles = ("NAM_TRE", "NU_TRE", "NAM_GIA", "NU_GIA")
    fake_whisper = SimpleNamespace(transcribe=lambda *a, **k: (iter(utterances), {}))

    try:
        make_test_mp4(job / "input.mp4", seconds=5)
        with (
            patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=lambda *a, **k: fake_whisper)}),
            patch.object(speaker_diarization, "diarize_nemotron3") as diarize,
            patch.object(gpt_bridge, "estimate_segment_voice_hints") as estimate_pitch,
        ):
            for _ in range(2):
                exec_notebook_cell("NB01_China*.ipynb", "Bước 1: Chép lời tiếng Trung", env)
            diarize.assert_not_called()
            estimate_pitch.assert_not_called()

        transcript = json.loads((job / "step1_transcript_zh.json").read_text(encoding="utf-8"))
        assert len(transcript) == 4 and all("speaker_ids" not in cue for cue in transcript)
        assert not (job / "step1_voice_hints.json").exists()
        prompt = (job / "prompts_for_gpt" / "PROMPT_DICH_FULL.txt").read_text(encoding="utf-8")
        assert "SRT 1 GIỌNG" in prompt
        assert not any(tag in prompt for tag in ("[NAM1]", "[NU1]", "[WHISPER]", "[RADIO]"))

        cues = "\n\n".join(
            f"{cue['id']}\n{fmt_srt_time(cue['start'])} --> {fmt_srt_time(cue['end'])}\n[{role}] Lời thoại {i}"
            for i, (cue, role) in enumerate(zip(transcript, roles), 1)
        )
        (job / "translated_vi.srt").write_text(
            f"```srt\n[CAST_NU_GIA: Đoan Trang]\n\n{cues}\n```\nCần nghe lại: #4 (00:00:03,100)\n",
            encoding="utf-8",
        )
        CountingMockTTS.calls.clear()
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB01_China*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
        assert [(Path(voice), text) for voice, text in CountingMockTTS.calls] == [
            (sample, f"Lời thoại {i}") for i in range(1, 5)
        ]
        assert [cue["text"] for cue in env["aligned_subs"]] == [f"Lời thoại {i}" for i in range(1, 5)]
    finally:
        env["CKPT"].release_lock()
