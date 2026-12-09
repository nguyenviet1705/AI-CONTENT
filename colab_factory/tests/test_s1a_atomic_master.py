"""T01 & T02 regression tests for S1A (B06a: Master safety & media validation)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from unittest.mock import patch

import psutil
import pytest

from conftest import (
    FACTORY_ROOT,
    full_decode_ok,
    init_test_workspace,
    make_test_mp4,
    make_test_png,
    make_tone_wav,
    sha256_file,
)


def _kill_ffmpeg_mid_render(
    python_snippet: str,
    args: list[str],
    target_mp4: Path,
    existing_mp4: Path,
) -> tuple[int, str]:
    """Copy existing_mp4 to target_mp4, run renderer subprocess, terminate ffmpeg once writing starts."""
    shutil.copyfile(existing_mp4, target_mp4)
    old_size = target_mp4.stat().st_size
    staging_parent = target_mp4.parent
    before_names = set(p.name for p in staging_parent.iterdir())

    env = os.environ.copy()
    env["PYTHONPATH"] = str(FACTORY_ROOT)
    cmd = [sys.executable, "-B", "-c", python_snippet, *args]

    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env) as proc:
        killed = False
        deadline = monotonic() + 25.0
        while proc.poll() is None and monotonic() < deadline:
            # Trigger kill as soon as either target was clobbered OR a staging file gained bytes
            cur_names = set(p.name for p in staging_parent.iterdir())
            new_files = [staging_parent / n for n in (cur_names - before_names)]
            staging_active = any(
                p.is_file() and ".staging_" in p.name and p.stat().st_size > 0
                for p in new_files
            )
            target_clobbered = (not target_mp4.exists()) or (target_mp4.stat().st_size != old_size)
            if staging_active or target_clobbered:
                for child in psutil.Process(proc.pid).children(recursive=True):
                    if child.name().lower() in {"ffmpeg.exe", "ffmpeg"}:
                        try:
                            child.terminate()
                            killed = True
                        except psutil.NoSuchProcess:
                            pass
                if killed:
                    break
            sleep(0.02)
        _, stderr = proc.communicate(timeout=60)
    return proc.returncode, stderr.decode("utf-8", errors="replace")


# ==============================================================================
# T01: Master protection across NB01, NB02, NB03 renderers
# ==============================================================================

def test_t01_kill_mid_render_preserves_old_master_nb03(tmp_path: Path):
    ws = init_test_workspace(tmp_path)
    old_master = make_test_mp4(tmp_path / "good_old.mp4", seconds=2.0)
    old_hash = sha256_file(old_master)
    cover = make_test_png(tmp_path / "cover.png")
    audio = make_tone_wav(tmp_path / "audio.wav", seconds=12.0, channels=2)
    target = tmp_path / "out_audiobook.mp4"

    snippet = (
        "import sys; from pathlib import Path; "
        "from studio_core.video_renderer import render_audiobook_video; "
        "render_audiobook_video(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), "
        "Path(sys.argv[4]), 'Test Title', template='A_wave', prefer_nvenc=False)"
    )
    rc, _ = _kill_ffmpeg_mid_render(snippet, [str(cover), str(audio), str(target), str(ws)], target, old_master)
    assert rc != 0, "Killed FFmpeg render must exit non-zero"
    assert target.exists(), "Old master must still exist"
    assert sha256_file(target) == old_hash, "Old master MP4 was overwritten or corrupted!"
    ok, err = full_decode_ok(target)
    assert ok, f"Old master failed decode: {err}"


def test_t01_kill_mid_render_preserves_old_master_nb01(tmp_path: Path):
    ws = init_test_workspace(tmp_path)
    old_master = make_test_mp4(tmp_path / "good_old.mp4", seconds=2.0)
    old_hash = sha256_file(old_master)
    src = make_test_mp4(tmp_path / "src.mp4", seconds=8.0)
    audio = make_tone_wav(tmp_path / "audio.wav", seconds=8.0, channels=2)
    target = tmp_path / "out_remake.mp4"

    snippet = (
        "import sys; from pathlib import Path; "
        "from studio_core.video_renderer import render_remake_mode_a_video; "
        "render_remake_mode_a_video(Path(sys.argv[1]), Path(sys.argv[2]), [], Path(sys.argv[3]), "
        "Path(sys.argv[4]), aspect='9:16', burn_subtitles=False, prefer_nvenc=False)"
    )
    rc, _ = _kill_ffmpeg_mid_render(snippet, [str(src), str(audio), str(target), str(ws)], target, old_master)
    assert rc != 0
    assert target.exists() and sha256_file(target) == old_hash
    ok, err = full_decode_ok(target)
    assert ok, err


def test_t01_kill_mid_render_preserves_old_master_nb02(tmp_path: Path):
    ws = init_test_workspace(tmp_path)
    old_master = make_test_mp4(tmp_path / "good_old.mp4", seconds=2.0)
    old_hash = sha256_file(old_master)
    img1 = make_test_png(tmp_path / "s1.png")
    audio = make_tone_wav(tmp_path / "audio.wav", seconds=12.0, channels=2)
    target = tmp_path / "out_horror.mp4"

    snippet = (
        "import sys; from pathlib import Path; "
        "from studio_core.video_renderer import render_horror_video; "
        "render_horror_video([{'scene_id':'01','duration':12.0,'image_path':sys.argv[1]}], "
        "Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), prefer_nvenc=False)"
    )
    rc, _ = _kill_ffmpeg_mid_render(snippet, [str(img1), str(audio), str(target), str(ws)], target, old_master)
    assert rc != 0
    assert target.exists() and sha256_file(target) == old_hash
    ok, err = full_decode_ok(target)
    assert ok, err


def test_t01_first_run_failure_leaves_no_master_and_retry_succeeds(tmp_path: Path):
    from studio_core.video_renderer import render_audiobook_video

    ws = init_test_workspace(tmp_path)
    cover = make_test_png(tmp_path / "cover.png")
    bad_audio = tmp_path / "bad.wav"
    bad_audio.write_bytes(b"not a wav file at all")
    good_audio = make_tone_wav(tmp_path / "good.wav", seconds=2.0, channels=2)
    target = tmp_path / "first_run.mp4"

    with pytest.raises(Exception):
        render_audiobook_video(cover, bad_audio, target, ws, "First Run", template="A_wave", prefer_nvenc=False)
    assert not target.exists(), "Failed first run must not leave target MP4 behind"
    assert not list(tmp_path.glob(".staging_*")), "Failed run must clean up staging file"

    # Retry succeeds
    out = render_audiobook_video(cover, good_audio, target, ws, "First Run", template="A_wave", prefer_nvenc=False)
    assert out == target and target.exists()
    ok, err = full_decode_ok(target)
    assert ok, err


def test_t01_first_run_kill_mid_render_leaves_no_master(tmp_path: Path):
    ws = init_test_workspace(tmp_path)
    cover = make_test_png(tmp_path / "cover.png")
    audio = make_tone_wav(tmp_path / "audio.wav", seconds=12.0, channels=2)
    target = tmp_path / "brand_new_master.mp4"
    assert not target.exists()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(FACTORY_ROOT)
    snippet = (
        "import sys; from pathlib import Path; "
        "from studio_core.video_renderer import render_audiobook_video; "
        "render_audiobook_video(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), "
        "Path(sys.argv[4]), 'First Kill', template='A_wave', prefer_nvenc=False)"
    )
    cmd = [sys.executable, "-B", "-c", snippet, str(cover), str(audio), str(target), str(ws)]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env) as proc:
        killed = False
        deadline = monotonic() + 20.0
        while proc.poll() is None and monotonic() < deadline:
            if any(p.is_file() and ".staging_" in p.name and p.stat().st_size > 0 for p in tmp_path.iterdir()):
                for child in psutil.Process(proc.pid).children(recursive=True):
                    if child.name().lower() in {"ffmpeg.exe", "ffmpeg"}:
                        try:
                            child.terminate()
                            killed = True
                        except psutil.NoSuchProcess:
                            pass
                if killed:
                    break
            sleep(0.02)
        proc.communicate(timeout=60)
    assert proc.returncode != 0
    assert not target.exists(), "First-run killed mid-render must NOT leave target MP4 behind!"
    assert not list(tmp_path.glob(".staging_*")), "Staged file must be cleaned up on FFmpeg kill!"


def test_t01_probe_failure_and_replace_failure_preserve_old_master(tmp_path: Path):
    from studio_core import colab_env
    from studio_core.video_renderer import render_audiobook_video

    ws = init_test_workspace(tmp_path)
    old_master = make_test_mp4(tmp_path / "old.mp4", seconds=1.5)
    old_hash = sha256_file(old_master)
    target = tmp_path / "protected.mp4"
    shutil.copyfile(old_master, target)
    cover = make_test_png(tmp_path / "cover.png")
    audio = make_tone_wav(tmp_path / "good.wav", seconds=1.5, channels=2)

    assert hasattr(colab_env, "validate_media"), "S1A requires colab_env.validate_media"

    # 1. Probe/validation fails on staged output -> old master untouched
    with patch.object(colab_env, "validate_media", side_effect=RuntimeError("simulated probe failure")):
        with pytest.raises(RuntimeError, match="simulated probe failure"):
            render_audiobook_video(cover, audio, target, ws, "ProbeFail", template="A_wave", prefer_nvenc=False)
    assert sha256_file(target) == old_hash
    assert not list(tmp_path.glob(".staging_*"))

    # 2. os.replace fails -> old master untouched
    with patch("os.replace", side_effect=OSError("simulated replace failure")):
        with pytest.raises(OSError, match="simulated replace failure"):
            render_audiobook_video(cover, audio, target, ws, "ReplaceFail", template="A_wave", prefer_nvenc=False)
    assert sha256_file(target) == old_hash
    assert not list(tmp_path.glob(".staging_*"))


def test_t01_no_shared_fixed_temp_names_left_behind(tmp_path: Path):
    from studio_core.audio_mixer import mix_horror_4track
    from studio_core.video_renderer import render_horror_video

    ws = init_test_workspace(tmp_path)
    voice = make_tone_wav(tmp_path / "v.wav", seconds=2.0)
    mixed = tmp_path / "mixed.wav"
    mix_horror_4track(voice, None, None, [], [], ws / "assets/sfx", mixed)
    assert not (tmp_path / "_tmp_master_voice.wav").exists()

    img = make_test_png(tmp_path / "s1.png")
    out_mp4 = tmp_path / "horror.mp4"
    render_horror_video([{"scene_id": "01", "duration": 2.0, "image_path": str(img)}], mixed, out_mp4, ws, prefer_nvenc=False)
    assert not (tmp_path / "_tmp_clips").exists(), "Must not create shared fixed _tmp_clips directory"
    assert not list(tmp_path.glob(".staging_*"))


# ==============================================================================
# T02: Strict media contract validation
# ==============================================================================

def test_t02_media_validation_contract(tmp_path: Path):
    from studio_core import colab_env

    assert hasattr(colab_env, "validate_media"), "S1A requires colab_env.validate_media"
    assert hasattr(colab_env, "probe_media"), "S1A requires colab_env.probe_media"

    # 1. Garbage 16-byte WAV -> reject
    garbage_wav = tmp_path / "garbage.wav"
    garbage_wav.write_bytes(b"invalid WAV data")
    with pytest.raises(Exception):
        colab_env.validate_media(garbage_wav, kind="wav")

    # 2. Valid WAV truncated at tail -> reject!
    valid_wav = make_tone_wav(tmp_path / "valid.wav", seconds=2.0)
    info = colab_env.validate_media(valid_wav, kind="wav")
    assert info["duration"] > 1.9

    trunc_wav = tmp_path / "truncated.wav"
    raw = valid_wav.read_bytes()
    trunc_wav.write_bytes(raw[:-4096])  # valid RIFF header, missing tail bytes
    with pytest.raises(Exception):
        colab_env.validate_media(trunc_wav, kind="wav")

    # 3. Corrupted PNG -> reject; valid PNG -> pass
    valid_png = make_test_png(tmp_path / "valid.png")
    colab_env.validate_media(valid_png, kind="image")
    bad_png = tmp_path / "bad.png"
    bad_png.write_bytes(valid_png.read_bytes()[:64])
    with pytest.raises(Exception):
        colab_env.validate_media(bad_png, kind="image")

    # 4. MP4 missing audio track -> reject when expect_audio=True; valid MP4 -> pass
    vid_only = make_test_mp4(tmp_path / "vid_only.mp4", seconds=1.5, with_audio=False)
    with pytest.raises(Exception):
        colab_env.validate_media(vid_only, kind="mp4", expect_video=True, expect_audio=True)

    good_mp4 = make_test_mp4(tmp_path / "good.mp4", seconds=1.5, with_audio=True)
    mp4_info = colab_env.validate_media(good_mp4, kind="mp4", expect_video=True, expect_audio=True, full_decode=True)
    assert mp4_info["duration"] > 1.3

    # 5. MP4 with corrupted tail -> reject on full_decode=True
    corrupt_tail_mp4 = tmp_path / "corrupt_tail.mp4"
    mp4_bytes = bytearray(good_mp4.read_bytes())
    corrupt_tail_mp4.write_bytes(bytes(mp4_bytes[:-2048]))
    with pytest.raises(Exception):
        colab_env.validate_media(corrupt_tail_mp4, kind="mp4", expect_video=True, expect_audio=True, full_decode=True)
