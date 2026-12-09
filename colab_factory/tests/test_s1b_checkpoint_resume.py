"""T03 regression tests for S1B (B01: Checkpoint v2, fingerprints, single writer, notebook warm/stale cache)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from conftest import (
    CountingMockTTS,
    exec_notebook_cell,
    full_decode_ok,
    init_test_workspace,
    make_test_mp4,
    make_tone_wav,
    sha256_file,
)


# ==============================================================================
# Unit-level T03: Checkpoint v2 schema, fingerprints, corruption, single writer
# ==============================================================================

def test_t03_fingerprint_preserves_list_order_and_hashes_content():
    from studio_core import checkpoint as ck_mod

    assert hasattr(ck_mod, "compute_fingerprint"), "S1B requires compute_fingerprint()"
    fp_ab = ck_mod.compute_fingerprint({"chapters": ["ch1", "ch2"], "speed": 1.0})
    fp_ba = ck_mod.compute_fingerprint({"chapters": ["ch2", "ch1"], "speed": 1.0})
    fp_same = ck_mod.compute_fingerprint({"speed": 1.0, "chapters": ["ch1", "ch2"]})
    assert fp_ab != fp_ba, "List order must affect fingerprint!"
    assert fp_ab == fp_same, "Dict key order must be canonicalized!"


def test_t03_corrupt_json_shape_and_legacy_v1_handling(tmp_path: Path):
    from studio_core.checkpoint import JobCheckpoint

    # 1. Wrong JSON shape {"steps": []} must NOT crash with AttributeError
    bad_dir = tmp_path / "bad_shape"
    bad_dir.mkdir()
    (bad_dir / "checkpoint.json").write_text('{"steps": []}', encoding="utf-8")
    ck = JobCheckpoint(bad_dir)
    assert ck.is_done("speech") is False
    assert any(p.name.startswith("checkpoint.json.corrupt") for p in bad_dir.iterdir())

    # 2. Legacy v1 checkpoint: preserved as backup, steps treated as needing re-verification
    v1_dir = tmp_path / "legacy_v1"
    v1_dir.mkdir()
    wav = make_tone_wav(v1_dir / "voice.wav", seconds=1.0)
    (v1_dir / "checkpoint.json").write_text(
        json.dumps({"steps": {"speech": {"status": "done", "outputs": ["voice.wav"]}}, "meta": {}}),
        encoding="utf-8",
    )
    ck_v1 = JobCheckpoint(v1_dir)
    assert ck_v1.is_done("speech", fingerprint="new_fp") is False
    assert (v1_dir / "checkpoint.v1.backup.json").exists(), "Must preserve v1 backup for recovery"


def test_t03_same_size_edit_missing_sidecar_and_truncated_wav_invalidate(tmp_path: Path):
    from studio_core.checkpoint import JobCheckpoint

    job = tmp_path / "integrity"
    job.mkdir()
    wav = make_tone_wav(job / "voice.wav", seconds=1.5)
    srt = job / "subs.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nAAA\n", encoding="utf-8")

    ck = JobCheckpoint(job)
    ck.mark_done("tts", outputs=[wav, srt], fingerprint="fp_v1")
    assert ck.is_done("tts", fingerprint="fp_v1") is True

    # 1. Modify sidecar with EXACT SAME BYTE LENGTH -> must invalidate via digest!
    old_len = srt.stat().st_size
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nBBB\n", encoding="utf-8")
    assert srt.stat().st_size == old_len
    assert ck.is_done("tts", fingerprint="fp_v1") is False

    # Restore and re-mark
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nAAA\n", encoding="utf-8")
    ck.mark_done("tts", outputs=[wav, srt], fingerprint="fp_v1")
    assert ck.is_done("tts", fingerprint="fp_v1") is True

    # 2. Delete sidecar -> must invalidate
    srt.unlink()
    assert ck.is_done("tts", fingerprint="fp_v1") is False

    # Restore and re-mark
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nAAA\n", encoding="utf-8")
    ck.mark_done("tts", outputs=[wav, srt], fingerprint="fp_v1")

    # 3. Truncate WAV tail -> must invalidate
    wav.write_bytes(wav.read_bytes()[:-4096])
    assert ck.is_done("tts", fingerprint="fp_v1") is False


def test_t03_single_writer_and_no_lost_updates_locally(tmp_path: Path):
    from studio_core import checkpoint as ck_mod
    from studio_core.checkpoint import JobCheckpoint

    job = tmp_path / "concurrent"
    job.mkdir()

    # 1. Explicit job lock rejects second active writer
    assert hasattr(ck_mod, "JobWriterLock"), "S1B requires single-writer JobWriterLock"
    lock1 = ck_mod.JobWriterLock(job)
    lock1.acquire()
    try:
        lock2 = ck_mod.JobWriterLock(job)
        with pytest.raises(ck_mod.JobLockedError):
            lock2.acquire()
    finally:
        lock1.release()

    # After release, new writer can acquire cleanly
    with ck_mod.JobWriterLock(job):
        pass

    # 2. Two JobCheckpoint instances from same snapshot must NOT silently lose writer_a
    a = JobCheckpoint(job)
    b = JobCheckpoint(job)
    a.mark_done("writer_a", fingerprint="fp_a")
    with pytest.raises(ck_mod.ConcurrentCheckpointError):
        b.mark_done("writer_b", fingerprint="fp_b")
    reloaded = JobCheckpoint(job)
    assert "writer_a" in reloaded.state["steps"], "writer_a must not be lost!"


# ==============================================================================
# End-to-end Notebook T03: NB01, NB02, NB03 warm hits & cache invalidation
# ==============================================================================

def test_t03_nb01_remake_warm_hit_and_stale_edit_invalidation(tmp_path: Path):
    from studio_core import tts_vieneu, video_renderer

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01*.ipynb", "Cấu hình Job Remake", env)
    job = env["JOB_DIR"]
    src_video = make_test_mp4(job / "input.mp4", seconds=4.0, color=(30, 60, 90))
    env["CKPT"].set_meta("source_video", str(src_video))
    srt_file = job / "translated_vi.srt"
    srt_file.write_text(
        "1\n00:00:00,000 --> 00:00:01,800\nCâu đầu tiên bản gốc.\n\n"
        "2\n00:00:02,000 --> 00:00:03,800\nCâu thứ hai bản gốc.\n",
        encoding="utf-8",
    )

    render_calls = 0
    orig_render = video_renderer.render_remake_mode_a_video

    def counted_render(*args, **kwargs):
        nonlocal render_calls
        render_calls += 1
        return orig_render(*args, **kwargs)

    with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
        video_renderer, "render_remake_mode_a_video", side_effect=counted_render
    ):
        # Run 1 (cold)
        exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
        exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
        assert len(CountingMockTTS.calls) == 2
        assert render_calls == 1
        wav_h1 = sha256_file(job / "step2_dubbed_voice.wav")
        mp4_h1 = sha256_file(env["out_mp4"])
        assert full_decode_ok(env["out_mp4"])[0]

        # Run 2 (warm hit - identical inputs) -> must NOT re-run TTS or render!
        CountingMockTTS.calls.clear()
        exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
        exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
        assert len(CountingMockTTS.calls) == 0, "Warm hit should not re-run TTS"
        assert render_calls == 1, "Warm hit should not re-run render"
        assert sha256_file(env["out_mp4"]) == mp4_h1

        # Run 3: Edit translated_vi.srt -> MUST re-run TTS & render with new text!
        srt_file.write_text(
            "1\n00:00:00,000 --> 00:00:01,800\nNội dung bản dịch hoàn toàn mới.\n\n"
            "2\n00:00:02,000 --> 00:00:03,800\nCâu thứ hai cũng đã đổi.\n",
            encoding="utf-8",
        )
        exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
        exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
        assert len(CountingMockTTS.calls) == 2, "Edited SRT must invalidate TTS cache!"
        assert render_calls == 2, "Edited SRT must invalidate render cache!"
        assert env["aligned_subs"][0]["text"] == "Nội dung bản dịch hoàn toàn mới."
        assert sha256_file(job / "step2_dubbed_voice.wav") != wav_h1
        assert sha256_file(env["out_mp4"]) != mp4_h1

        # Run 4: Replace input.mp4 with different visual -> render MUST re-run (TTS stays warm!)
        CountingMockTTS.calls.clear()
        make_test_mp4(job / "input.mp4", seconds=4.0, color=(150, 40, 40))
        exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
        exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
        assert render_calls == 3, "Replaced source video must invalidate final render!"


def test_t03_nb02_horror_warm_hit_and_edit_script_voice_speed_seed(tmp_path: Path):
    from studio_core import tts_vieneu, video_renderer

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env)
    exec_notebook_cell("NB02*.ipynb", "Bước 1: Đào Outlier", env)
    job = env["JOB_DIR"]
    demo_script = job / "sample_final_script.md"
    demo_script.write_text(
        "[SCENE: 01 | Corridor]\n[VOICE: narrator]\nCâu mở đầu ngắn gọn.\n[SCENE: 02 | Door]\nCâu kết ngắn gọn.\n",
        encoding="utf-8",
    )

    render_calls = 0
    orig_render = video_renderer.render_horror_video

    def counted_render(*args, **kwargs):
        nonlocal render_calls
        render_calls += 1
        return orig_render(*args, **kwargs)

    with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
        video_renderer, "render_horror_video", side_effect=counted_render
    ):
        # Run 1 (cold)
        exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
        exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)
        assert len(CountingMockTTS.calls) == 2
        assert render_calls == 1
        wav_h1 = sha256_file(job / "step3_voice_raw.wav")
        mp4_h1 = sha256_file(env["final_mp4"])
        thumb_h1 = sha256_file(job / "EP001_thumbnail.png")

        # Run 2 (warm hit) -> NO re-synthesis, NO re-render!
        CountingMockTTS.calls.clear()
        exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
        exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)
        assert len(CountingMockTTS.calls) == 0, "Warm hit must reuse TTS!"
        assert render_calls == 1, "Warm hit must reuse final MP4!"
        assert sha256_file(env["final_mp4"]) == mp4_h1

        # Run 3: Edit script -> new WAV & new MP4!
        demo_script.write_text(
            "[SCENE: 01 | Corridor]\n[VOICE: narrator]\nKịch bản đã thay đổi hoàn toàn.\n[SCENE: 02 | Door]\nĐoạn kết mới.\n",
            encoding="utf-8",
        )
        exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
        exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
        exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)
        assert len(CountingMockTTS.calls) == 2
        assert render_calls == 2
        wav_h2 = sha256_file(job / "step3_voice_raw.wav")
        assert wav_h2 != wav_h1

        # Run 4: Change VOICE_SPEED (without editing script) -> new WAV (old _fx.wav NOT reused!)
        CountingMockTTS.calls.clear()
        env["VOICE_SPEED"] = 1.05
        exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
        wav_h3 = sha256_file(job / "step3_voice_raw.wav")
        assert wav_h3 != wav_h2, "Changing VOICE_SPEED must produce new voice WAV!"

        # Run 5: Change THUMB_HEADLINE & IMAGE_SEED -> images/thumb step MUST invalidate!
        env["THUMB_HEADLINE"] = "TIÊU ĐỀ MỚI"
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env, {"IMAGE_SEED = 2026": "IMAGE_SEED = 9999"})
        assert sha256_file(job / "EP001_thumbnail.png") != thumb_h1, "Changing headline/seed must regenerate thumbnail!"


def test_t03_nb03_audiobook_warm_hit_and_reorder_or_voice_change(tmp_path: Path):
    from studio_core import tts_vieneu, video_renderer

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB03*.ipynb", "Cấu hình Truyện Audio", env, {'VIDEO_TEMPLATE = "A_wave"': 'VIDEO_TEMPLATE = "A_still"'})
    job = env["JOB_DIR"]
    story = job / "story.txt"
    story.write_text("Chương 1: Một\nNội dung chương một.\n\nChương 2: Hai\nNội dung chương hai.\n", encoding="utf-8")

    render_calls = 0
    orig_render = video_renderer.render_audiobook_video

    def counted_render(*args, **kwargs):
        nonlocal render_calls
        render_calls += 1
        return orig_render(*args, **kwargs)

    with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
        video_renderer, "render_audiobook_video", side_effect=counted_render
    ):
        # Run 1 (cold)
        exec_notebook_cell("NB03*.ipynb", "Bước 1: Đọc, Làm Sạch", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 3: Hậu Kỳ Chuẩn Nghe Đêm", env)
        assert len(CountingMockTTS.calls) == 4  # 2 titles + 2 paragraphs
        assert render_calls == 1
        wav_h1 = sha256_file(job / "step2_book_voice.wav")
        mp4_h1 = sha256_file(env["out_mp4"])

        # Run 2 (warm hit)
        CountingMockTTS.calls.clear()
        exec_notebook_cell("NB03*.ipynb", "Bước 1: Đọc, Làm Sạch", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 3: Hậu Kỳ Chuẩn Nghe Đêm", env)
        assert len(CountingMockTTS.calls) == 0, "Warm hit must not re-run TTS"
        assert render_calls == 1, "Warm hit must not re-run render"
        assert sha256_file(env["out_mp4"]) == mp4_h1

        # Run 3: Reorder chapters (EXACT SAME length!) -> MUST rebuild WAV & MP4!
        story.write_text("Chương 2: Hai\nNội dung chương hai.\n\nChương 1: Một\nNội dung chương một.\n", encoding="utf-8")
        exec_notebook_cell("NB03*.ipynb", "Bước 1: Đọc, Làm Sạch", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 3: Hậu Kỳ Chuẩn Nghe Đêm", env)
        wav_h2 = sha256_file(job / "step2_book_voice.wav")
        assert wav_h2 != wav_h1, "Reordering chapters must produce new audio!"
        assert render_calls == 2
        tl = json.loads((job / "step2_chapters_timeline.json").read_text(encoding="utf-8"))
        assert tl[0]["title"].startswith("Chương 2")

        # Run 4: Change NARRATOR_VOICE -> MUST re-synthesize with new voice!
        CountingMockTTS.calls.clear()
        env["NARRATOR_VOICE"] = "Thanh Bình"
        exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
        exec_notebook_cell("NB03*.ipynb", "Bước 3: Hậu Kỳ Chuẩn Nghe Đêm", env)
        assert len(CountingMockTTS.calls) == 4
        assert sha256_file(job / "step2_book_voice.wav") != wav_h2
        assert render_calls == 3


def test_t03_nb02_old_fallback_png_does_not_bypass_sdxl_or_seed(tmp_path: Path):
    from studio_core import image_gen, tts_vieneu
    from conftest import make_test_png

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env)
    exec_notebook_cell("NB02*.ipynb", "Bước 1: Đào Outlier", env)
    job = env["JOB_DIR"]
    (job / "sample_final_script.md").write_text(
        "[SCENE: 01 | Hallway]\nMột.\n[SCENE: 02 | Door]\nHai.\n", encoding="utf-8"
    )

    sdxl_calls = []

    class FakeSDXL:
        def __init__(self, width=1024, height=576):
            pass

        def generate(self, prompt, out_path, seed=42, skip_existing=True, **_kw):
            sdxl_calls.append((Path(out_path).name, seed))
            col = ((seed * 37) % 200 + 20, (seed * 19) % 200 + 20, 90)
            return make_test_png(Path(out_path), color=col, size=(1280, 720), label=f"SDXL-{seed}")

        def close(self):
            pass

    with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
        image_gen, "SDXLLightningGenerator", FakeSDXL
    ):
        exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
        exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
        # Step A: CPU fallback run generates fallback scene_01.png and scene_02.png
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        fb_h1 = sha256_file(job / "scenes" / "scene_01.png")
        assert len(sdxl_calls) == 0

        # Step B: Switch to CUDA -> old fallback PNGs must NOT bypass SDXL generation!
        env["HW"] = {"cuda": True, "nvenc": False}
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        assert len(sdxl_calls) == 2, f"Expected SDXL to replace 2 old fallback PNGs, got {sdxl_calls}"
        sdxl_h1 = sha256_file(job / "scenes" / "scene_01.png")
        assert sdxl_h1 != fb_h1

        # Step C: Warm hit with same seed -> 0 new SDXL calls
        sdxl_calls.clear()
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        assert len(sdxl_calls) == 0

        # Step D: Change IMAGE_SEED -> regenerates both scenes (old SDXL PNGs do NOT bypass!)
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env, {"IMAGE_SEED = 2026": "IMAGE_SEED = 7777"})
        assert len(sdxl_calls) == 2
        assert sha256_file(job / "scenes" / "scene_01.png") != sdxl_h1
