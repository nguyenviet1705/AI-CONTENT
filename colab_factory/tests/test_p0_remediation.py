"""Regression tests reproducing Agent 2's independent findings R01-R08 (P0/P1/P2).

All tests are written first to prove RED against pre-remediation HEAD (67a1ad7),
then verified GREEN after remediation without weakening any assertion.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from conftest import (
    CountingMockTTS,
    exec_notebook_cell,
    full_decode_ok,
    init_test_workspace,
    make_test_mp4,
    make_test_png,
    make_tone_wav,
    sha256_file,
)


# ==============================================================================
# R01 (P0): Notebook single-writer lock enforcement & atomic serialized _save()
# ==============================================================================

def test_r01a_notebooks_enforce_writer_lock_and_manual_recovery(tmp_path: Path):
    from studio_core import checkpoint as ck_mod

    ws = init_test_workspace(tmp_path)
    cases = [
        ("NB01*.ipynb", "Cấu hình Job Remake", ws / "jobs" / "01_remake" / "CN_VIDEO_01"),
        ("NB02*.ipynb", "Cấu hình Tập Kinh Dị", ws / "jobs" / "02_horror" / "EP001"),
        ("NB03*.ipynb", "Cấu hình Truyện Audio", ws / "jobs" / "03_audiobook" / "TRUYEN_01"),
    ]

    for nb_glob, cfg_title, job_dir in cases:
        # 1. Active JobWriterLock held externally MUST block notebook Cell 3 before mutating anything
        with ck_mod.JobWriterLock(job_dir):
            env_blocked = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
            with pytest.raises(ck_mod.JobLockedError):
                exec_notebook_cell(nb_glob, cfg_title, env_blocked)

        # 2. Normal notebook Cell 3 acquires .job.lock and blocks a second independent session
        env1 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
        exec_notebook_cell(nb_glob, cfg_title, env1)
        assert (job_dir / ".job.lock").exists(), f"{nb_glob} Cell 3 must create .job.lock"

        env2 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
        with pytest.raises(ck_mod.JobLockedError):
            exec_notebook_cell(nb_glob, cfg_title, env2)

        # Re-running Cell 3 in the SAME notebook session (same env) must succeed cleanly
        exec_notebook_cell(nb_glob, cfg_title, env1)
        assert (job_dir / ".job.lock").exists()

        # 3. Clean release allows a fresh session to resume
        env1["CKPT"].release_lock()
        assert not (job_dir / ".job.lock").exists()

        # 4. Simulated crashed/killed writer leaves stale .job.lock:
        #    default resume MUST stay blocked (no TTL steal), explicit FORCE_UNLOCK_JOB=True recovers.
        stale_lock = ck_mod.JobWriterLock(job_dir)
        stale_lock.acquire()
        env3 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
        with pytest.raises(ck_mod.JobLockedError):
            exec_notebook_cell(nb_glob, cfg_title, env3)

        env4 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
        exec_notebook_cell(
            nb_glob,
            cfg_title,
            env4,
            {"FORCE_UNLOCK_JOB = False": "FORCE_UNLOCK_JOB = True"},
        )
        assert (job_dir / ".job.lock").exists()
        env4["CKPT"].release_lock()


def test_r01b_concurrent_checkpoint_save_serializes_with_zero_lost_updates(tmp_path: Path):
    from studio_core import checkpoint as ck_mod

    job = tmp_path / "concurrent_race"
    job.mkdir()
    a = ck_mod.JobCheckpoint(job)
    b = ck_mod.JobCheckpoint(job)

    real_replace = ck_mod.os.replace
    both_entered = threading.Event()
    in_replace_count = 0
    count_lock = threading.Lock()

    def delayed_replace(src, dst):
        nonlocal in_replace_count
        if Path(dst) == job / "checkpoint.json":
            with count_lock:
                in_replace_count += 1
                if in_replace_count >= 2:
                    both_entered.set()
            # Give the other thread a wide window to attempt _read_disk_revision() if unlocked
            time.sleep(0.18)
        return real_replace(src, dst)

    outcomes = []

    def run_mark(inst, name, fp):
        try:
            inst.mark_done(name, fingerprint=fp)
            outcomes.append(("ok", name))
        except ck_mod.ConcurrentCheckpointError:
            outcomes.append(("conflict", name))

    with patch.object(ck_mod.os, "replace", delayed_replace), ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_mark, a, "writer_a", "A")
        f2 = pool.submit(run_mark, b, "writer_b", "B")
        f1.result(timeout=15)
        f2.result(timeout=15)

    ok_names = [name for kind, name in outcomes if kind == "ok"]
    conflict_names = [name for kind, name in outcomes if kind == "conflict"]
    assert not both_entered.is_set(), "Two _save() calls entered os.replace concurrently (TOCTOU race)!"
    assert len(ok_names) == 1 and len(conflict_names) == 1, f"Expected 1 ok + 1 conflict, got {outcomes}"

    reloaded = ck_mod.JobCheckpoint(job)
    assert list(reloaded.state["steps"].keys()) == ok_names, (
        f"Lost update detected! Winner={ok_names}, disk={list(reloaded.state['steps'].keys())}"
    )
    assert reloaded.state["revision"] == 1

    # Also verify that even a direct JobCheckpoint(job).mark_done() is blocked when another writer holds JobWriterLock
    with ck_mod.JobWriterLock(job):
        rogue = ck_mod.JobCheckpoint(job)
        with pytest.raises(ck_mod.JobLockedError):
            rogue.mark_done("rogue_step", fingerprint="R")


# ==============================================================================
# R02 (P0): NB01 Remake source/transcript lineage & safe same-transcript warm hit
# ==============================================================================

def test_r02_nb01_source_change_blocks_stale_dub_and_keeps_same_transcript_warm_hit(tmp_path: Path):
    from studio_core import tts_vieneu

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01*.ipynb", "Cấu hình Job Remake", env, {'ASPECT_RATIO = "9:16"': 'ASPECT_RATIO = "16:9"'})
    try:
        job = env["JOB_DIR"]
        src_video = make_test_mp4(job / "input.mp4", seconds=2.4, color=(30, 60, 90), freq=330.0)
        srt_file = job / "translated_vi.srt"
        srt_file.write_text("1\n00:00:00,000 --> 00:00:01,500\nBản dịch cho nhà kho.\n", encoding="utf-8")

        class FixtureWhisper:
            text = "仓库"

            def __init__(self, *_, **__):
                pass

            def transcribe(self, *_, **__):
                return ([SimpleNamespace(start=0.0, end=1.5, text=self.text)], {})

        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.dict(
            sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=FixtureWhisper)}
        ):
            # Initial complete run on video 1 ("仓库")
            exec_notebook_cell("NB01*.ipynb", "Bước 1: Chép lời tiếng Trung", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
            mp4_h1 = sha256_file(env["out_mp4"])
            dub_h1 = sha256_file(job / "step2_dubbed_voice.wav")
            assert len(CountingMockTTS.calls) == 1

            # Replace input.mp4 with SAME duration (2.4s) but DIFFERENT content & ASR transcript ("机场")
            make_test_mp4(src_video, seconds=2.4, color=(200, 90, 20), freq=900.0)
            FixtureWhisper.text = "机场"
            exec_notebook_cell("NB01*.ipynb", "Bước 1: Chép lời tiếng Trung", env)
            assert env["segments_zh"][0]["text"] == "机场"

            # Step 2 MUST refuse to pair old translated_vi.srt with new transcript!
            with pytest.raises(RuntimeError) as exc_step2:
                exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            assert type(exc_step2.value).__name__ == "StaleTranslationError", (
                f"Expected StaleTranslationError, got {type(exc_step2.value).__name__}: {exc_step2.value}"
            )
            assert sha256_file(job / "step2_dubbed_voice.wav") == dub_h1

            # Step 3 MUST ALSO refuse to pair stale dub with new transcript if Step 2 was skipped!
            with pytest.raises(RuntimeError) as exc_step3:
                exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
            assert type(exc_step3.value).__name__ == "StaleTranslationError"
            assert sha256_file(env["out_mp4"]) == mp4_h1, "Old valid master MP4 must not be overwritten on stale dub!"

            # Once user updates translated_vi.srt for the new video, Step 2 & Step 3 succeed cleanly
            CountingMockTTS.calls.clear()
            srt_file.write_text("1\n00:00:00,000 --> 00:00:01,500\nBản dịch mới cho sân bay.\n", encoding="utf-8")
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
            assert len(CountingMockTTS.calls) == 1
            assert env["aligned_subs"][0]["text"] == "Bản dịch mới cho sân bay."
            mp4_h2 = sha256_file(env["out_mp4"])
            assert mp4_h2 != mp4_h1
            assert full_decode_ok(env["out_mp4"])[0]

            # Video-only replacement whose ASR transcript stays IDENTICAL ("机场"):
            # Step 2 MUST stay a WARM HIT (0 TTS calls), while Step 3 re-renders the new visuals!
            CountingMockTTS.calls.clear()
            make_test_mp4(src_video, seconds=2.4, color=(20, 160, 70), freq=900.0)
            exec_notebook_cell("NB01*.ipynb", "Bước 1: Chép lời tiếng Trung", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            assert len(CountingMockTTS.calls) == 0, "Identical transcript after visual-only replace must reuse dub!"
            exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)
            assert sha256_file(env["out_mp4"]) != mp4_h2
            assert full_decode_ok(env["out_mp4"])[0]
    finally:
        if hasattr(env.get("CKPT"), "release_lock"):
            env["CKPT"].release_lock()


# ==============================================================================
# R03 (P0): Truncated & tampered intermediate WAV chunks must NEVER be reused
# ==============================================================================

def test_r03_truncated_and_tampered_intermediate_wavs_are_rebuilt(tmp_path: Path):
    from studio_core import tts_vieneu
    from studio_core.colab_env import probe_duration

    ws = init_test_workspace(tmp_path)

    # --- A. NB01 truncated raw chunk (12,500B > 1000B) & same-size tampered chunk ---
    CountingMockTTS.calls.clear()
    env1 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01*.ipynb", "Cấu hình Job Remake", env1)
    try:
        job1 = env1["JOB_DIR"]
        src1 = make_test_mp4(job1 / "input.mp4", seconds=2.4)
        env1["CKPT"].set_meta("source_video", str(src1))
        (job1 / "translated_vi.srt").write_text(
            "1\n00:00:00,000 --> 00:00:01,900\nĐêm khuya tầng hầm bỗng yên tĩnh đến bất thường và lạnh lẽo.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env1)
            orig_end = env1["aligned_subs"][0]["end"]
            orig_dub_hash = sha256_file(job1 / "step2_dubbed_voice.wav")
            raw_chunk = next((job1 / "dub_chunks").rglob("*_raw.wav"))
            assert raw_chunk.stat().st_size > 40000

            # 1) Truncate to 12,500 bytes (still > 1000 bytes!) and invalidate step sidecar
            raw_chunk.write_bytes(raw_chunk.read_bytes()[:12500])
            (job1 / f"{env1['JOB_NAME']}_sub_vi.srt").unlink()
            CountingMockTTS.calls.clear()

            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env1)
            assert len(CountingMockTTS.calls) == 1, "Truncated raw WAV chunk was silently reused instead of rebuilt!"
            assert abs(env1["aligned_subs"][0]["end"] - orig_end) < 0.05, (
                f"Duration shrunk from {orig_end:.3f}s to {env1['aligned_subs'][0]['end']:.3f}s!"
            )
            assert sha256_file(job1 / "step2_dubbed_voice.wav") == orig_dub_hash

            # 2) Same-size byte corruption inside PCM data (header stays valid!)
            tampered = bytearray(raw_chunk.read_bytes())
            for i in range(1000, 2000):
                tampered[i] ^= 0xAA
            raw_chunk.write_bytes(bytes(tampered))
            (job1 / f"{env1['JOB_NAME']}_sub_vi.srt").unlink()
            CountingMockTTS.calls.clear()

            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env1)
            assert len(CountingMockTTS.calls) == 1, "Same-size tampered raw WAV chunk must be rebuilt via manifest digest!"
            assert sha256_file(job1 / "step2_dubbed_voice.wav") == orig_dub_hash
    finally:
        if hasattr(env1.get("CKPT"), "release_lock"):
            env1["CKPT"].release_lock()

    # --- B. NB02 truncated intermediate FX WAV chunk ---
    CountingMockTTS.calls.clear()
    env2 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env2)
    try:
        job2 = env2["JOB_DIR"]
        (job2 / "sample_final_script.md").write_text(
            "[SCENE: 01 | Corridor]\n[VOICE: narrator]\n"
            "Hai giờ sáng hành lang tầng hầm bỗng vang lên những tiếng bước chân nặng nề chậm rãi tiến lại gần.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env2, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
            exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env2)
            orig_dur2 = probe_duration(job2 / "step3_voice_raw.wav", strict=True)
            fx_chunk = next((job2 / "tts_chunks").rglob("*_fx.wav"))
            assert fx_chunk.stat().st_size > 40000
            fx_chunk.write_bytes(fx_chunk.read_bytes()[:12500])
            (job2 / "step3_timeline.json").unlink()

            exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env2)
            rebuilt_dur2 = probe_duration(job2 / "step3_voice_raw.wav", strict=True)
            assert abs(rebuilt_dur2 - orig_dur2) < 0.08, (
                f"NB02 truncated FX WAV was reused! {orig_dur2:.3f}s -> {rebuilt_dur2:.3f}s"
            )
    finally:
        if hasattr(env2.get("CKPT"), "release_lock"):
            env2["CKPT"].release_lock()

    # --- C. NB03 truncated cached chapter WAV ---
    CountingMockTTS.calls.clear()
    env3 = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB03*.ipynb", "Cấu hình Truyện Audio", env3)
    try:
        job3 = env3["JOB_DIR"]
        (job3 / "story.txt").write_text(
            "Chương 1: Đêm Mưa\n"
            "Ngoài hiên gió thổi qua hàng tre nghe xào xạc rất lâu giữa đêm khuya yên tĩnh lạ thường.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB03*.ipynb", "Bước 1: Đọc, Làm Sạch", env3)
            exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env3)
            orig_dur3 = probe_duration(job3 / "step2_book_voice.wav", strict=True)
            chap_wav = next((job3 / "chapters_wav").glob("chapter_*.wav"))
            assert chap_wav.stat().st_size > 40000
            # Truncate cached chapter WAV AND also truncate a raw sub-chunk inside parts_*
            chap_wav.write_bytes(chap_wav.read_bytes()[:12500])
            sub_raw = next((job3 / "chapters_wav").rglob("p_0001_raw.wav"))
            sub_raw.write_bytes(sub_raw.read_bytes()[:12500])
            (job3 / "step2_chapters_timeline.json").unlink()

            CountingMockTTS.calls.clear()
            exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env3)
            rebuilt_dur3 = probe_duration(job3 / "step2_book_voice.wav", strict=True)
            assert len(CountingMockTTS.calls) >= 1, "Truncated NB03 sub-chunk must be re-synthesized!"
            assert abs(rebuilt_dur3 - orig_dur3) < 0.08, (
                f"NB03 truncated chapter/sub-chunk WAV was reused! {orig_dur3:.3f}s -> {rebuilt_dur3:.3f}s"
            )
    finally:
        if hasattr(env3.get("CKPT"), "release_lock"):
            env3["CKPT"].release_lock()


# ==============================================================================
# R04 (P0): Damaged/truncated faststart MP4 MUST fail default staged_output()
# ==============================================================================

def test_r04_damaged_faststart_mp4_rejected_by_default_staged_output(tmp_path: Path):
    from studio_core import colab_env
    from studio_core.checkpoint import JobCheckpoint

    master = tmp_path / "master.mp4"
    make_test_mp4(master, seconds=2.4, color=(40, 80, 120), with_audio=True)
    old_hash = sha256_file(master)
    payload = master.read_bytes()

    # Case 1: Faststart MP4 truncated to 78% (moov intact at head, mdat cut short)
    truncated = payload[: round(len(payload) * 0.78)]
    with pytest.raises(colab_env.MediaValidationError):
        with colab_env.staged_output(master, kind="mp4") as staging:
            staging.write_bytes(truncated)
    assert sha256_file(master) == old_hash, "Truncated faststart MP4 overwrote valid master!"
    assert not list(tmp_path.glob(".staging_*"))
    assert full_decode_ok(master)[0]

    # Case 2: Same-size faststart MP4 with corrupted tail bytes (box sizes intact, payload damaged)
    corrupt_tail = bytearray(payload)
    for i in range(max(0, len(corrupt_tail) - 4096), len(corrupt_tail)):
        corrupt_tail[i] ^= 0xFF
    with pytest.raises(colab_env.MediaValidationError):
        with colab_env.staged_output(master, kind="mp4") as staging:
            staging.write_bytes(bytes(corrupt_tail))
    assert sha256_file(master) == old_hash, "Tail-corrupted same-size faststart MP4 overwrote valid master!"
    assert not list(tmp_path.glob(".staging_*"))

    # Case 3: Checkpoint mark_done MUST also reject a truncated faststart MP4
    bad_mp4 = tmp_path / "bad_faststart.mp4"
    bad_mp4.write_bytes(truncated)
    ck = JobCheckpoint(tmp_path)
    with pytest.raises(colab_env.MediaValidationError):
        ck.mark_done("final", [bad_mp4], fingerprint="clip")
    assert ck.is_done("final", [bad_mp4], fingerprint="clip") is False


# ==============================================================================
# R05 (P1): NB02 legacy v1 fallback regenerated on GPU; headline edit skips SDXL
# ==============================================================================

def test_r05_nb02_legacy_v1_fallback_and_headline_edit_decoupling(tmp_path: Path):
    from studio_core import image_gen

    ws = init_test_workspace(tmp_path)
    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env)
    try:
        job = env["JOB_DIR"]
        scenes = job / "scenes"
        scenes.mkdir(parents=True, exist_ok=True)

        # Legacy v1 state: fallback scene_01.png + user manual custom scene_03.png
        fb_scene = scenes / "scene_01.png"
        image_gen.create_fallback_dark_bg(fb_scene)
        fb_hash = sha256_file(fb_scene)

        manual_scene = scenes / "scene_03.png"
        make_test_png(manual_scene, color=(140, 30, 55), size=(1280, 720), label="USER MANUAL")
        manual_hash = sha256_file(manual_scene)

        (job / "checkpoint.json").write_text(
            json.dumps({
                "steps": {"images_and_thumb": {"status": "done", "outputs": ["scenes/scene_01.png"]}},
                "meta": {},
            }),
            encoding="utf-8",
        )
        # Re-run config cell in same session to trigger v1 migration
        exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env)

        (job / "step3_timeline.json").write_text(
            json.dumps({
                "scenes": [
                    {"scene_id": "01", "prompt": "night hallway"},
                    {"scene_id": "02", "prompt": "foggy stairs"},
                    {"scene_id": "03", "prompt": "manual photo"},
                ]
            }),
            encoding="utf-8",
        )
        env["HW"]["cuda"] = True
        generated = []

        class FakeSDXL:
            def __init__(self, **_):
                pass

            def generate(self, *, out_path, seed=42, **_):
                generated.append(Path(out_path).name)
                return make_test_png(Path(out_path), color=(22, 100, 30), size=(1280, 720), label=f"SDXL-{seed}")

            def close(self):
                pass

        with patch.object(image_gen, "SDXLLightningGenerator", FakeSDXL):
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
            assert "scene_01.png" in generated, "Legacy v1 fallback scene_01.png must be regenerated on GPU!"
            assert "scene_02.png" in generated, "Missing scene_02.png must be generated on GPU!"
            assert "scene_03.png" not in generated, "Custom manual scene_03.png must be preserved!"
            assert sha256_file(fb_scene) != fb_hash
            assert sha256_file(manual_scene) == manual_hash
            thumb_h1 = sha256_file(job / f"{env['EPISODE_ID']}_thumbnail.png")

            # Editing THUMB_HEADLINE only MUST NOT re-invoke SDXL (0 GPU calls!)
            generated.clear()
            env["THUMB_HEADLINE"] = "CÂU TIÊU ĐỀ MỚI"
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
            assert generated == [], f"Thumbnail headline edit unexpectedly re-ran SDXL: {generated}"
            assert sha256_file(job / f"{env['EPISODE_ID']}_thumbnail.png") != thumb_h1
            assert env["CKPT"].is_done("images_and_thumb", fingerprint=env["img_fp"]) is True
    finally:
        if hasattr(env.get("CKPT"), "release_lock"):
            env["CKPT"].release_lock()


# ==============================================================================
# R06 (P1): Corrupt nested v2 checkpoint (path=None) & negative revision recover
# ==============================================================================

def test_r06_corrupt_nested_v2_and_negative_revision_recover_cleanly(tmp_path: Path):
    from studio_core.checkpoint import JobCheckpoint

    for case_name, revision, outputs in [
        ("invalid_nested_path", 1, [{"path": None, "sha256": "x", "size": 5}]),
        ("negative_revision", -1, []),
    ]:
        job = tmp_path / case_name
        job.mkdir(parents=True)
        (job / "checkpoint.json").write_text(
            json.dumps({
                "schema_version": 2,
                "revision": revision,
                "meta": {},
                "steps": {"old": {"status": "done", "outputs": outputs}},
            }),
            encoding="utf-8",
        )
        ck = JobCheckpoint(job)
        ck.summary()  # must NOT crash with TypeError
        ck.mark_done("new", fingerprint="fp_new")  # must NOT raise ConcurrentCheckpointError
        assert ck.is_done("new", fingerprint="fp_new") is True
        assert any(p.name.startswith("checkpoint.json.corrupt") for p in job.iterdir())


# ==============================================================================
# R07 (P2): NB03 removing or replacing chuyen_chuong.wav updates book audio
# ==============================================================================

def test_r07_nb03_removed_and_replaced_chime_updates_audio(tmp_path: Path):
    from studio_core import tts_vieneu

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()
    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB03*.ipynb", "Cấu hình Truyện Audio", env)
    try:
        job = env["JOB_DIR"]
        (job / "story.txt").write_text("Chương 1\nGiữa đêm có mưa.\nChương 2\nSáng rồi.", encoding="utf-8")
        bell = ws / "assets" / "sfx" / "chuyen_chuong.wav"
        make_tone_wav(bell, seconds=0.45, freq=1200.0)

        exec_notebook_cell("NB03*.ipynb", "Bước 1: Đọc, Làm Sạch", env)
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
            wav_h1 = sha256_file(job / "step2_book_voice.wav")
            ch2_start_1 = env["chap_timeline"][1]["start_sec"]

            # Remove chime -> audio must change, Chapter 2 shifts earlier, 0 TTS re-runs!
            bell.unlink()
            CountingMockTTS.calls.clear()
            exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
            wav_h2 = sha256_file(job / "step2_book_voice.wav")
            ch2_start_2 = env["chap_timeline"][1]["start_sec"]
            assert wav_h2 != wav_h1, "Removing chuyen_chuong.wav did not change step2_book_voice.wav!"
            assert ch2_start_2 < ch2_start_1 - 0.30, (
                f"Expected Chapter 2 start to move earlier after chime removal: {ch2_start_1}s -> {ch2_start_2}s"
            )
            assert not (job / "chapters_wav" / "_chime_48k.wav").exists()
            assert len(CountingMockTTS.calls) == 0, "Removing chime should still reuse unchanged chapter WAVs"

            # Replace chime with a longer 0.8s tone -> audio updates & Chapter 2 shifts later!
            make_tone_wav(bell, seconds=0.80, freq=880.0)
            CountingMockTTS.calls.clear()
            exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
            wav_h3 = sha256_file(job / "step2_book_voice.wav")
            ch2_start_3 = env["chap_timeline"][1]["start_sec"]
            assert wav_h3 != wav_h2 and wav_h3 != wav_h1
            assert ch2_start_3 > ch2_start_2 + 0.60
            assert len(CountingMockTTS.calls) == 0
    finally:
        if hasattr(env.get("CKPT"), "release_lock"):
            env["CKPT"].release_lock()


# ==============================================================================
# R08 (P2): Zero ffprobe spawns on make_silence_wav & fast WAV validation
# ==============================================================================

def test_r08_make_silence_wav_zero_ffprobe_and_strict_wav_integrity(tmp_path: Path):
    from studio_core import colab_env, tts_vieneu

    real_run = subprocess.run
    ffprobe_calls = 0

    def counting_run(cmd, *args, **kwargs):
        nonlocal ffprobe_calls
        if cmd and Path(str(cmd[0])).stem.lower() == "ffprobe":
            ffprobe_calls += 1
        return real_run(cmd, *args, **kwargs)

    t0 = time.perf_counter()
    with patch.object(subprocess, "run", side_effect=counting_run):
        for k in range(24):
            tts_vieneu.make_silence_wav(tmp_path / f"sil_{k:02d}.wav", 0.1)
    elapsed = time.perf_counter() - t0

    assert ffprobe_calls == 0, f"make_silence_wav spawned ffprobe {ffprobe_calls} times (expected 0)!"
    assert elapsed <= 0.30, f"24x make_silence_wav too slow: {elapsed:.3f}s (expected <= 0.30s)"

    # Integrity must remain strict (0 ffprobe spawns still rejects garbage and truncated WAVs)
    garbage = tmp_path / "garbage.wav"
    garbage.write_bytes(b"invalid WAV data")
    with patch.object(subprocess, "run", side_effect=counting_run):
        with pytest.raises(colab_env.MediaValidationError):
            colab_env.validate_media(garbage, kind="wav")

        valid_wav = tmp_path / "sil_00.wav"
        trunc = tmp_path / "trunc.wav"
        trunc.write_bytes(valid_wav.read_bytes()[:-1024])
        with pytest.raises(colab_env.MediaValidationError):
            colab_env.validate_media(trunc, kind="wav")
    assert ffprobe_calls == 0
