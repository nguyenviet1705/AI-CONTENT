import json
import sys
from types import SimpleNamespace
from unittest.mock import patch

from conftest import CountingMockTTS, exec_notebook_cell, make_test_mp4
from studio_core import speaker_diarization, tts_vieneu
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


def test_nb01_uses_nemotron_once_and_reads_four_cast_roles(tmp_path):
    root = setup_workspace(tmp_path, mount_drive=False)
    env = {"ROOT": root, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01*.ipynb", "Cấu hình Job Remake", env)
    env["MULTI_SPEAKER_MODE"] = True
    env["USE_DEMUCS_FOR_CLEAN_ASR"] = False
    job = env["JOB_DIR"]
    utterances = [SimpleNamespace(start=i + 0.1, end=i + 0.9, text="你好。") for i in range(4)]
    turns = [(i, i + 1, f"SPEAKER_{i:02d}") for i in range(4)]
    roles = ("NAM_TRE", "NU_TRE", "NAM_GIA", "NU_GIA")
    fake_whisper = SimpleNamespace(transcribe=lambda *a, **k: (iter(utterances), {}))

    try:
        make_test_mp4(job / "input.mp4", seconds=5)
        with (
            patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=lambda *a, **k: fake_whisper)}),
            patch.object(speaker_diarization, "diarize_nemotron3", return_value=turns) as diarize,
        ):
            for _ in range(2):
                exec_notebook_cell("NB01*.ipynb", "Bước 1: Chép lời tiếng Trung", env)
            diarize.assert_called_once()

        transcript = json.loads((job / "step1_transcript_zh.json").read_text(encoding="utf-8"))
        assert [cue["speaker_ids"] for cue in transcript] == [[speaker] for _, _, speaker in turns]
        prompt = (job / "prompts_for_gpt" / "PROMPT_DICH_FULL.txt").read_text(encoding="utf-8")
        assert all(f"[{role}]" in prompt for role in roles)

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
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
        expected = zip(("Minh Triết", "Mai Anh", "Thiền Tâm Đức", "Đoan Trang"), (f"Lời thoại {i}" for i in range(1, 5)))
        assert dict(CountingMockTTS.calls) == dict(expected)
        assert [cue["text"] for cue in env["aligned_subs"]] == [f"Lời thoại {i}" for i in range(1, 5)]
    finally:
        env["CKPT"].release_lock()
