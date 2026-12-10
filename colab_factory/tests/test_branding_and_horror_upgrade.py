"""Tests for 3-channel branding/fonts, NB02 custom user images mode, and heavy horror sound design."""

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

from PIL import Image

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


def _extract_top_right_crop(mp4_path: Path, out_png: Path) -> bytes:
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", "1.0", "-i", str(mp4_path), "-frames:v", "1", str(out_png),
        ],
        check=True,
    )
    with Image.open(out_png) as im:
        w, h = im.size
        crop = im.crop((w // 2, 0, w, h // 4)).convert("RGB")
        return crop.tobytes()


def test_channel_brands_and_vietnamese_fonts_render_on_all_three_pipelines(tmp_path: Path):
    from studio_core.colab_env import find_font, get_channel_brand
    from studio_core.video_renderer import (
        render_audiobook_video,
        render_horror_video,
        render_remake_mode_a_video,
    )

    ws = init_test_workspace(tmp_path)
    brands = {k: get_channel_brand(ws, k) for k in ("horror", "remake", "audiobook")}
    assert brands["horror"]["name"] == "ĐÊM LẠNH"
    assert brands["remake"]["name"] == "PHIM GỌN"
    assert brands["audiobook"]["name"] == "TRẠM ĐÊM"
    assert len({b["name"] for b in brands.values()}) == 3
    for k, b in brands.items():
        fp = find_font(ws, bold=True, preferred_name=b["font"])
        assert fp is not None and fp.name == b["font"], f"Missing font {b['font']} for {k}"

    audio = make_tone_wav(tmp_path / "a.wav", seconds=2.0, channels=2)
    img = make_test_png(tmp_path / "bg.png", color=(25, 30, 40), size=(1280, 720))

    # 1. Horror MP4 with vs without watermark -> visible corner difference + decode OK
    mp4_h_plain = tmp_path / "horror_plain.mp4"
    mp4_h_wm = tmp_path / "horror_wm.mp4"
    tl = [{"scene_id": "01", "duration": 2.0, "image_path": str(img)}]
    render_horror_video(tl, audio, mp4_h_plain, ws, prefer_nvenc=False, channel_watermark="")
    render_horror_video(
        tl, audio, mp4_h_wm, ws, prefer_nvenc=False,
        channel_watermark=brands["horror"]["name"],
        watermark_font=brands["horror"]["font"],
    )
    assert full_decode_ok(mp4_h_wm)[0]
    assert _extract_top_right_crop(mp4_h_plain, tmp_path / "f1.png") != _extract_top_right_crop(mp4_h_wm, tmp_path / "f2.png")

    # 2. Remake MP4 with channel watermark -> decode OK
    src = make_test_mp4(tmp_path / "src.mp4", seconds=2.0)
    mp4_r = tmp_path / "remake_wm.mp4"
    render_remake_mode_a_video(
        src, audio, [], mp4_r, ws, aspect="16:9", burn_subtitles=False, prefer_nvenc=False,
        channel_watermark=brands["remake"]["name"],
        watermark_font=brands["remake"]["font"],
    )
    assert full_decode_ok(mp4_r)[0]

    # 3. Audiobook MP4 with channel watermark -> decode OK
    mp4_b = tmp_path / "book_wm.mp4"
    render_audiobook_video(
        img, audio, mp4_b, ws, "Truyện Test", template="A_still", prefer_nvenc=False,
        channel_watermark=brands["audiobook"]["name"],
        watermark_font=brands["audiobook"]["font"],
    )
    assert full_decode_ok(mp4_b)[0]


def test_nb02_custom_user_images_mode_uses_jpg_png_with_zero_sdxl(tmp_path: Path):
    from studio_core import image_gen, tts_vieneu

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": True, "nvenc": False}}
    exec_notebook_cell(
        "NB02*.ipynb",
        "Cấu hình Tập Kinh Dị",
        env,
        {
            'IMAGE_SOURCE_MODE = "Tự vẽ bằng AI - SDXL GPU (ai_sdxl)"':
            'IMAGE_SOURCE_MODE = "Dùng ảnh tôi tự tải lên thư mục scenes/ (custom_images)"'
        },
    )
    try:
        job = env["JOB_DIR"]
        scenes_dir = job / "scenes"
        # User drops only 2 custom JPGs for a 3-scene script + a custom thumb_bg.jpg!
        Image.new("RGB", (800, 600), (140, 20, 20)).save(scenes_dir / "anh_mot.jpg", quality=92)
        Image.new("RGB", (800, 600), (20, 120, 40)).save(scenes_dir / "anh_hai.jpg", quality=92)
        Image.new("RGB", (800, 600), (20, 40, 150)).save(scenes_dir / "thumb_bg.jpg", quality=92)

        (job / "sample_final_script.md").write_text(
            "[SCENE: 01 | A]\nMột.\n[SCENE: 02 | B]\nHai.\n[SCENE: 03 | C]\nBa.\n",
            encoding="utf-8",
        )

        sdxl_calls = []

        class ForbiddenSDXL:
            def __init__(self, **_):
                sdxl_calls.append("INIT")

        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
            image_gen, "SDXLLightningGenerator", ForbiddenSDXL
        ):
            exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
            exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)

        assert sdxl_calls == [], "custom_images mode must NEVER initialize SDXL!"
        for sid in ("01", "02", "03"):
            out_p = scenes_dir / f"scene_{sid}.png"
            assert out_p.exists()
            with Image.open(out_p) as im:
                assert im.size == (1280, 720)
        assert (job / f"{env['EPISODE_ID']}_thumbnail.png").exists()
    finally:
        env["CKPT"].release_lock()


def test_nb02_heavy_horror_sound_design_whisper_and_episode_custom_sfx(tmp_path: Path):
    from studio_core import tts_vieneu
    from studio_core.starter_audio import ensure_starter_audio_pack

    ws = init_test_workspace(tmp_path)
    # Ensure new heavy starter SFX exist
    pack = ensure_starter_audio_pack(ws)
    for rel in ("sfx/riser_cang.wav", "sfx/tieng_rac.wav", "sfx/tieng_tho.wav", "sfx/kim_loai_roi.wav", "music/horror/starter_heavy_horror_drone.wav"):
        assert rel in pack and pack[rel].exists()

    CountingMockTTS.calls.clear()
    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env)
    try:
        assert env["HORROR_AUDIO_STYLE"] == "heavy"
        assert env["CHANNEL_WATERMARK"] == "ĐÊM LẠNH"
        job = env["JOB_DIR"]

        # Drop an episode-specific custom SFX in JOB_DIR/sfx/
        ep_sfx = job / "sfx" / "custom_gach_nut.wav"
        make_tone_wav(ep_sfx, seconds=0.5, freq=520.0)

        (job / "sample_final_script.md").write_text(
            "[SCENE: 01 | Dark room]\n"
            "[VOICE: narrator]\nĐêm khuya bức tường kêu rắc.\n"
            "[SFX: tieng_rac]\n[SFX: custom_gach_nut]\n"
            "[SFX: riser_cang]\n[NHẠC TẮT 1.2s]\n"
            "[VOICE: whisper]\nMở cửa đi.\n"
            "[VOICE: narrator]\n[SFX: boom_impact]\nHết.\n",
            encoding="utf-8",
        )

        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
            exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)

        mp4 = env["final_mp4"]
        assert mp4.exists() and full_decode_ok(mp4)[0]
        wav_h1 = sha256_file(job / "step5_master_audio_4track.wav")

        # Replacing episode-specific SFX MUST invalidate Step 5 checkpoint and update mix!
        make_tone_wav(ep_sfx, seconds=0.6, freq=880.0)
        exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)
        assert sha256_file(job / "step5_master_audio_4track.wav") != wav_h1
    finally:
        env["CKPT"].release_lock()


def test_starter_audio_pack_generates_all_35_valid_audible_wavs(tmp_path: Path):
    import numpy as np
    import soundfile as sf
    from studio_core.colab_env import validate_media
    from studio_core.starter_audio import STARTER_HORROR_SFX_NAMES, ensure_starter_audio_pack

    pack = ensure_starter_audio_pack(tmp_path)
    assert len(pack) == 38
    assert len(STARTER_HORROR_SFX_NAMES) == 24
    for rel in (
        "music/remake/starter_remake_dramatic.wav",
        "music/remake/starter_remake_chill.wav",
        "music/remake/starter_remake_upbeat.wav",
    ):
        assert rel in pack and pack[rel].exists()
    for rel, wav_p in pack.items():
        assert wav_p.exists(), f"Missing {rel}"
        info = validate_media(wav_p, kind="wav")
        assert info["duration"] > 0.4, f"Too short: {rel} ({info['duration']}s)"
        data, sr = sf.read(str(wav_p), dtype="float32")
        assert sr == 48000
        rms = float(np.sqrt(np.mean(data ** 2)))
        assert rms > 0.005, f"Nearly silent starter asset: {rel} (rms={rms})"


def test_nb02_inline_sfx_prompt_and_audioldm_auto_generation_cached(tmp_path: Path):
    from studio_core import sfx_ai_gen, tts_vieneu
    from studio_core.script_parser import parse_horror_script

    # 1. Verify parser handles both [SFX: name] and [SFX: name | custom English prompt]
    evs, _ = parse_horror_script(
        "[SCENE: 01 | Room]\n[SFX: go_cua]\n[SFX: co_dong_bong_da | stadium crowd cheering in bucket]\nXin chào.\n"
    )
    sfx_evs = [e for e in evs if e.kind == "sfx"]
    assert len(sfx_evs) == 2
    assert sfx_evs[0].sfx_name == "go_cua" and sfx_evs[0].sfx_prompt == ""
    assert sfx_evs[1].sfx_name == "co_dong_bong_da" and "stadium crowd" in sfx_evs[1].sfx_prompt

    # 2. Verify NB02 Step 5 invokes AudioLDMSFXGenerator once for missing custom SFX, then caches
    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()
    ai_calls = []

    class FakeAudioLDM:
        def __init__(self, **_):
            pass

        def generate(self, prompt, out_wav, **_):
            ai_calls.append((Path(out_wav).name, prompt))
            return make_tone_wav(Path(out_wav), seconds=0.8, freq=620.0)

        def close(self):
            pass

    env = {"ROOT": ws, "HW": {"cuda": True, "nvenc": False}}
    exec_notebook_cell(
        "NB02*.ipynb",
        "Cấu hình Tập Kinh Dị",
        env,
        {
            'IMAGE_SOURCE_MODE = "Tự vẽ bằng AI - SDXL GPU (ai_sdxl)"':
            'IMAGE_SOURCE_MODE = "Nền tối đơn giản - 0 GPU (fallback)"'
        },
    )
    try:
        job = env["JOB_DIR"]
        (job / "sample_final_script.md").write_text(
            "[SCENE: 01 | Dark room]\n"
            "[SFX: co_dong_bong_da | stadium crowd cheering through tiny bluetooth speaker]\n"
            "Tiếng cổ động viên vang lên từ chiếc thùng.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
            sfx_ai_gen, "AudioLDMSFXGenerator", FakeAudioLDM
        ):
            exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env, {"USE_SAMPLE_DEMO = False": "USE_SAMPLE_DEMO = True"})
            exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)
            assert len(ai_calls) == 1
            assert ai_calls[0][0] == "co_dong_bong_da.wav"
            assert "bluetooth speaker" in ai_calls[0][1]
            assert (job / "sfx" / "co_dong_bong_da.wav").exists()
            assert full_decode_ok(env["final_mp4"])[0]

            # Warm re-run: custom SFX already exists in job/sfx/ -> 0 new AI calls!
            ai_calls.clear()
            exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)
            assert ai_calls == []
    finally:
        env["CKPT"].release_lock()


def test_nb02_full_script_directives_auto_config_and_form_override(tmp_path: Path):
    from studio_core import image_gen, tts_vieneu

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()
    sdxl_calls = []

    class ForbiddenSDXL:
        def __init__(self, **_):
            sdxl_calls.append("INIT")

    env = {"ROOT": ws, "HW": {"cuda": True, "nvenc": False}}
    exec_notebook_cell("NB02*.ipynb", "Cấu hình Tập Kinh Dị", env)
    try:
        job = env["JOB_DIR"]
        (job / "final_script.md").write_text(
            "[TITLE: Phòng Trọ 4 Mét (Bản Full) | ĐÊM LẠNH]\n"
            "[THUMB: ĐỪNG MỞ CỬA]\n"
            "[BADGE: PHÒNG TRỌ 4 MÉT]\n"
            "[NARRATOR: Hải Đăng]\n"
            "[RADIO_VOICE: Quang Sơn]\n"
            "[ALT_VOICE: Trúc Ly]\n"
            "[PITCH: -0.9]\n"
            "[SPEED: 0.90]\n"
            "[AUDIO_STYLE: standard]\n"
            "[MUSIC: starter_horror_ghost_piano.wav]\n"
            "[AMBIENCE: den_re.wav]\n"
            "[OVERLAY: cctv]\n"
            "[CCTV: CAM-09  PHONG-4]\n"
            "[IMAGE_MODE: fallback]\n"
            "[SEED: 4040]\n"
            "[MUSIC_DB: -22]\n"
            "[AMBIENCE_DB: -28]\n"
            "[SFX_DB: -14]\n"
            "[CHANNEL: XÓM TRỌ MA]\n"
            "[DESCRIPTION: Mô tả ngắn tập phòng trọ 4 mét.]\n"
            "[TAGS: truyen ma, phong tro, dem lanh]\n\n"
            "[SCENE: 01 | Dark Vietnamese rental room]\n"
            "[VOICE: narrator]\n"
            "Nửa đêm cánh cửa sắt tự khép lại.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
            image_gen, "SDXLLightningGenerator", ForbiddenSDXL
        ):
            exec_notebook_cell("NB02*.ipynb", "Bước 2: Nạp & Kiểm tra", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 3: Tổng Hợp Giọng Đọc", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
            exec_notebook_cell("NB02*.ipynb", "Bước 5: Tự Động Sound Design", env)

        # Directives MUST NEVER leak into TTS speech, and [NARRATOR: Hải Đăng] must be used
        assert len(CountingMockTTS.calls) == 1
        assert CountingMockTTS.calls[0][0] == "Hải Đăng"
        assert "Nửa đêm cánh cửa sắt tự khép lại." in CountingMockTTS.calls[0][1]
        assert sdxl_calls == [], "[IMAGE_MODE: fallback] must bypass SDXL even with CUDA=True!"

        # Every directive from final_script.md must take effect automatically
        assert env["eff_narrator"] == "Hải Đăng"
        assert env["eff_radio"] == "Quang Sơn"
        assert env["eff_alt"] == "Trúc Ly"
        assert abs(env["eff_pitch"] - (-0.9)) < 1e-6
        assert abs(env["eff_speed"] - 0.90) < 1e-6
        assert env["audio_style"] == "standard"
        assert env["_img_mode"] == "fallback"
        assert env["eff_seed"] == 4040
        assert env["eff_headline"] == "ĐỪNG MỞ CỬA"
        assert env["eff_badge"] == "PHÒNG TRỌ 4 MÉT"
        assert env["music_path"].name == "starter_horror_ghost_piano.wav"
        assert env["ambience_path"].name == "den_re.wav"
        assert env["eff_overlay"] == "cctv"
        assert env["eff_cctv"] == "CAM-09  PHONG-4"
        assert abs(env["eff_music_db"] - (-22.0)) < 1e-6
        assert abs(env["eff_ambience_db"] - (-28.0)) < 1e-6
        assert abs(env["eff_sfx_db"] - (-14.0)) < 1e-6
        assert env["wm_text"] == "XÓM TRỌ MA"
        assert full_decode_ok(env["final_mp4"])[0]

        pack_txt = (job / f"{env['EPISODE_ID']}_youtube_upload_pack.txt").read_text(encoding="utf-8")
        assert "Phòng Trọ 4 Mét (Bản Full) | ĐÊM LẠNH" in pack_txt
        assert "Mô tả ngắn tập phòng trọ 4 mét." in pack_txt
        assert "truyen ma, phong tro, dem lanh" in pack_txt

        # Explicit Form override MUST beat file directive
        thumb_h1 = sha256_file(job / f"{env['EPISODE_ID']}_thumbnail.png")
        env["THUMB_HEADLINE"] = "TIÊU ĐỀ FORM ĐÈ"
        with patch.object(image_gen, "SDXLLightningGenerator", ForbiddenSDXL):
            exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        assert env["eff_headline"] == "TIÊU ĐỀ FORM ĐÈ"
        assert sha256_file(job / f"{env['EPISODE_ID']}_thumbnail.png") != thumb_h1

        # Turning off USE_SCRIPT_CONFIG ignores file tags completely
        env["USE_SCRIPT_CONFIG"] = False
        env["THUMB_HEADLINE"] = ""
        env["HW"]["cuda"] = False
        exec_notebook_cell("NB02*.ipynb", "Bước 4: Tạo 3–5 Ảnh POV", env)
        assert env["eff_headline"] == "CA TRỰC 2 GIỜ SÁNG"
    finally:
        env["CKPT"].release_lock()


def test_nb03_auto_directives_from_story_file_without_leaking_to_tts(tmp_path: Path):
    from studio_core import tts_vieneu

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB03*.ipynb", "Cấu hình Truyện Audio", env)
    try:
        job = env["JOB_DIR"]
        (job / "story.txt").write_text(
            "[TITLE: Quán Phở 3 Giờ Sáng (Bản Full)]\n"
            "[EPISODE: Tập 2 · Trạm Đêm]\n"
            "[NARRATOR: Thanh Bình]\n"
            "[SPEED: 0.91]\n"
            "[TEMPLATE: A_still]\n"
            "[MUSIC_DB: -28]\n"
            "[CHANNEL: TRẠM TRUYỆN]\n"
            "[DESCRIPTION: Mô tả riêng của tập audio.]\n"
            "[TAGS: tag_audio_1, tag_audio_2]\n\n"
            "Chương 1: Hơi nước giữa khuya\n"
            "Đêm lạnh ngoài đầu hẻm chỉ còn một ánh đèn vàng.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB03*.ipynb", "Bước 1: Đọc, Làm Sạch", env)
            exec_notebook_cell("NB03*.ipynb", "Bước 2: Đọc Truyện Theo Lô", env)
            exec_notebook_cell("NB03*.ipynb", "Bước 3: Hậu Kỳ Chuẩn Nghe Đêm", env)

        spoken_all = " ".join(c[1] for c in CountingMockTTS.calls)
        assert all(c[0] == "Thanh Bình" for c in CountingMockTTS.calls)
        assert "[TITLE:" not in spoken_all and "TRẠM TRUYỆN" not in spoken_all
        assert env["eff_narrator"] == "Thanh Bình"
        assert abs(env["eff_speed"] - 0.91) < 1e-6
        assert env["eff_book_title"] == "Quán Phở 3 Giờ Sáng (Bản Full)"
        assert env["eff_episode_label"] == "Tập 2 · Trạm Đêm"
        assert env["eff_template"] == "A_still"
        assert abs(env["eff_music_db"] - (-28.0)) < 1e-6
        assert env["wm_text"] == "TRẠM TRUYỆN"
        assert full_decode_ok(env["out_mp4"])[0]

        pack_txt = (job / f"{env['BOOK_JOB_NAME']}_youtube_upload_pack.txt").read_text(encoding="utf-8")
        assert "Quán Phở 3 Giờ Sáng (Bản Full) | Tập 2 · Trạm Đêm" in pack_txt
        assert "Mô tả riêng của tập audio." in pack_txt
        assert "tag_audio_1, tag_audio_2" in pack_txt
    finally:
        env["CKPT"].release_lock()


def test_nb01_optional_directives_in_translated_srt(tmp_path: Path):
    from studio_core import tts_vieneu

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01*.ipynb", "Cấu hình Job Remake", env)
    try:
        job = env["JOB_DIR"]
        src_video = make_test_mp4(job / "input.mp4", seconds=2.4, color=(40, 55, 80))
        env["CKPT"].set_meta("source_video", str(src_video))
        (job / "translated_vi.srt").write_text(
            "[NARRATOR: Quang Sơn]\n"
            "[ASPECT: 16:9]\n"
            "[MUSIC_DB: -25]\n"
            "[CHANNEL: PHIM TÓM TẮT]\n\n"
            "1\n"
            "00:00:00,000 --> 00:00:01,800\n"
            "Câu thoại Việt hóa ngắn gọn.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)

        assert len(CountingMockTTS.calls) == 1
        assert CountingMockTTS.calls[0][0] == "Quang Sơn"
        assert CountingMockTTS.calls[0][1] == "Câu thoại Việt hóa ngắn gọn."
        assert env["eff_narrator"] == "Quang Sơn"
        assert env["eff_aspect"] == "16:9"
        assert abs(env["eff_music_db"] - (-25.0)) < 1e-6
        assert env["wm_text"] == "PHIM TÓM TẮT"
        assert env["out_mp4"].name.endswith("_16x9.mp4")
        assert full_decode_ok(env["out_mp4"])[0]
    finally:
        env["CKPT"].release_lock()


def test_horror_parser_strips_markdown_and_linter_flags_ai_typos():
    from studio_core.script_parser import lint_horror_script, parse_horror_script

    # 1. Markdown formatting (**bold**, *italic*, > quote, - bullet, *** divider) stripped from TTS speech
    md_script = (
        "[THUMB: ĐÊM LẠNH]\n"
        "[MUSIC: starter_heavy_horror_drone.wav]\n"
        "[AMBIENCE: den_re.wav]\n"
        "[SCENE: 01 | Old Vietnamese narrow corridor with yellow bulb and iron door]\n"
        "[VOICE: narrator]\n"
        "**“Nam! Đừng mở cửa!”**\n"
        "*Cạch.*\n"
        "***\n"
        "> Giọng nói vang sát sau lưng.\n"
        "- Một bước chân nữa.\n"
    )
    events, _ = parse_horror_script(md_script)
    speech_lines = [e.text for e in events if e.kind == "speech"]
    assert speech_lines == [
        "“Nam! Đừng mở cửa!”",
        "Cạch.",
        "Giọng nói vang sát sau lưng.",
        "Một bước chân nữa.",
    ]
    assert lint_horror_script(md_script) == []

    # 2. Linter catches accented SFX, trailing note after tag, missing .wav, and unclosed voice
    bad_script = (
        "[MUSIC: starter_heavy_horror_drone]\n"
        "[AMBIENCE: mua_dem]\n"
        "[SCENE: 01 | " + " ".join(["word"] * 50) + "]\n"
        "[VOICE: unknown_role]\n"
        "[SFX: tiếng_gõ]\n"
        "[NGHỈ 1.5s] (tạo căng thẳng)\n"
        "Phần còn lại giữ nguyên đoạn giữa.\n"
    )
    bad_events, _ = parse_horror_script(bad_script)
    assert all("tạo căng thẳng" not in e.text for e in bad_events if e.kind == "speech")
    warnings = lint_horror_script(bad_script)
    joined = "\n".join(warnings)
    assert "tiếng_gõ" in joined
    assert "tạo căng thẳng" in joined
    assert "rút gọn" in joined
    assert "unknown_role" in joined
    assert "thiếu đuôi file" in joined
    assert "hơi dài" in joined


def test_nb01_voice_calibration_single_full_prompt_and_overlap_parts(tmp_path: Path):
    from studio_core.gpt_bridge import export_remake_translation_prompts, merge_micro_zh_segments
    from studio_core.tts_vieneu import calibrate_voice_rate

    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()
    eng = CountingMockTTS()
    cal = calibrate_voice_rate(eng, "Hải Đăng", ws / "assets" / "voice_samples", tmp_path / "cal", base_speed=1.05)
    assert cal["calibrated"] is True
    assert 2.4 <= cal["syllables_per_sec"] <= 6.2
    assert len(CountingMockTTS.calls) == 1

    # Micro-segment merge keeps timing accurate while joining tiny fragments
    micro = [
        {"id": 1, "start": 0.0, "end": 0.4, "text": "对"},
        {"id": 2, "start": 0.5, "end": 1.6, "text": "就是这样"},
        {"id": 3, "start": 3.0, "end": 4.2, "text": "下一句"},
    ]
    merged = merge_micro_zh_segments(micro)
    assert len(merged) == 2
    assert merged[0]["start"] == 0.0 and merged[0]["end"] == 1.6 and "对" in merged[0]["text"]

    # <= chunk_size -> 1 single PROMPT_DICH_FULL.txt with real calibrated Vietnamese word budget!
    out1 = tmp_path / "job_short"
    p_short = export_remake_translation_prompts(
        merged, out1, chunk_size=100, syllables_per_sec=cal["syllables_per_sec"], voice_label="Hải Đăng", base_speed=1.05
    )
    assert len(p_short) == 1 and p_short[0].name == "PROMPT_DICH_FULL.txt"
    txt_full = p_short[0].read_text(encoding="utf-8")
    assert "TOÀN BỘ VIDEO" in txt_full and "đẹp " in txt_full and "từ Việt, tối đa" in txt_full
    assert "Hải Đăng" in txt_full

    # > chunk_size -> splits into parts WITH 3-line overlap context on Part 2!
    many = [{"id": i + 1, "start": i * 2.0, "end": i * 2.0 + 1.5, "text": f"句子{i + 1}"} for i in range(45)]
    out2 = tmp_path / "job_long"
    p_long = export_remake_translation_prompts(many, out2, chunk_size=25, syllables_per_sec=4.0)
    assert len(p_long) == 2
    txt_p2 = p_long[1].read_text(encoding="utf-8")
    assert "NGỮ CẢNH CUỐI PHẦN TRƯỚC" in txt_p2
    assert "句子25" in txt_p2 and "句子24" in txt_p2 and "句子23" in txt_p2


def test_nb01_smooth_dub_scheduler_eliminates_speed_jumps_and_flags_overflow():
    from studio_core.tts_vieneu import plan_smooth_dub_schedule

    segs = [
        {"id": 1, "start": 0.0, "end": 2.0, "text": "Ngắn."},
        {"id": 2, "start": 2.1, "end": 3.5, "text": "Câu này bị dịch rất dài vượt quá khung giây."},
        {"id": 3, "start": 3.6, "end": 5.5, "text": "Ngắn lại."},
        {"id": 4, "start": 5.6, "end": 7.0, "text": "Hơi dài một chút thôi."},
    ]
    raw_durs = [0.8, 3.2, 0.9, 1.75]
    base_spd = 1.04
    max_ratio = 1.10
    max_delta = 0.05

    plan, warnings = plan_smooth_dub_schedule(
        raw_durs, segs, src_dur=8.0, base_speed=base_spd, max_speedup_ratio=max_ratio, max_step_delta=max_delta
    )
    speeds = [p["speed"] for p in plan]
    assert min(speeds) >= base_spd - 1e-6, f"Must NEVER slow down below base_speed: {speeds}"
    assert max(speeds) <= base_spd * max_ratio + 1e-6, f"Exceeded tight speedup cap: {speeds}"
    for k in range(1, len(speeds)):
        assert abs(speeds[k] - speeds[k - 1]) <= max_delta + 1e-4, f"Jarring speed jump: {speeds}"
    assert any("Câu #2" in w for w in warnings), f"Expected overflow QA warning for line #2, got {warnings}"


def test_nb01_three_audio_mix_modes_including_demucs_sfx_bed_and_low_original(tmp_path: Path):
    import shutil
    from studio_core import audio_mixer

    ws = init_test_workspace(tmp_path)
    src_mp4 = make_test_mp4(tmp_path / "src.mp4", seconds=2.5, freq=520.0, with_audio=True)
    voice_wav = make_tone_wav(tmp_path / "voice.wav", seconds=2.5, freq=260.0)
    music_wav = make_tone_wav(tmp_path / "music.wav", seconds=2.5, freq=390.0)

    # 1. clean_only -> no original bed
    bed_clean, mode_clean = audio_mixer.extract_original_audio_bed(src_mp4, tmp_path / "bed_c.wav", mode="clean_only")
    assert bed_clean is None and mode_clean == "clean_only"
    out_clean = audio_mixer.mix_remake_mode_a(voice_wav, music_wav, tmp_path / "mix_clean.wav")

    # 2. low_original -> real extracted audio bed mixed with auto-ducking
    bed_low, mode_low = audio_mixer.extract_original_audio_bed(src_mp4, tmp_path / "bed_l.wav", mode="low_original")
    assert bed_low is not None and bed_low.exists() and mode_low == "low_original"
    out_low = audio_mixer.mix_remake_mode_a(
        voice_wav, None, tmp_path / "mix_low.wav",
        original_audio_path=bed_low, original_audio_db=-16.0, filter_original_band=True,
    )
    assert out_low.exists() and sha256_file(out_low) != sha256_file(out_clean)

    # 3. demucs_sfx_bed (with mocked Demucs CLI creating no_vocals.wav)
    real_run = subprocess.run

    def fake_demucs_run(cmd, *args, **kwargs):
        if cmd and "demucs" in str(cmd[0]).lower():
            out_dir = Path(cmd[cmd.index("-o") + 1])
            stem_dir = out_dir / "htdemucs" / "src_48k_stereo"
            stem_dir.mkdir(parents=True, exist_ok=True)
            make_tone_wav(stem_dir / "no_vocals.wav", seconds=2.5, freq=740.0, channels=2)
            return subprocess.CompletedProcess(cmd, 0)
        return real_run(cmd, *args, **kwargs)

    with patch.object(shutil, "which", return_value="fake_demucs"), patch.object(
        subprocess, "run", side_effect=fake_demucs_run
    ):
        bed_demucs, mode_demucs = audio_mixer.extract_original_audio_bed(
            src_mp4, tmp_path / "bed_d.wav", mode="demucs_sfx_bed", has_cuda=False
        )
    assert bed_demucs is not None and bed_demucs.exists() and mode_demucs == "demucs_sfx_bed"
    out_demucs = audio_mixer.mix_remake_mode_a(
        voice_wav, music_wav, tmp_path / "mix_demucs.wav",
        original_audio_path=bed_demucs, original_audio_db=-16.0,
    )
    assert out_demucs.exists() and sha256_file(out_demucs) != sha256_file(out_clean)


def test_nb01_hardsub_blur_bottom_actually_blurs_16x9_inside_9x16_plus_shorts_subs_and_hook(tmp_path: Path):
    import numpy as np
    from studio_core.video_renderer import render_remake_mode_a_video

    ws = init_test_workspace(tmp_path)
    # Create a 16:9 source image with sharp high-contrast vertical black/white stripes ONLY in the bottom 12% (simulating Chinese hardsubs!)
    arr = np.full((720, 1280, 3), 45, dtype=np.uint8)
    for x in range(100, 1180):
        arr[635:710, x] = (255, 255, 255) if ((x // 4) % 2 == 0) else (0, 0, 0)
    src_img = tmp_path / "src_16x9_hardsub.png"
    Image.fromarray(arr).save(src_img)

    src_mp4 = tmp_path / "src_16x9.mp4"
    audio = make_tone_wav(tmp_path / "a.wav", seconds=2.0, channels=2)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-i", str(src_img), "-i", str(audio),
            "-c:v", "libx264", "-t", "2.0", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src_mp4),
        ],
        check=True,
    )

    subs = [{"id": 1, "start": 0.1, "end": 1.9, "text": "Một hai ba bốn năm sáu bảy tám chín mười mười một mười hai"}]
    out_none = tmp_path / "remake_no_blur.mp4"
    out_blur = tmp_path / "remake_blur.mp4"

    render_remake_mode_a_video(
        src_mp4, audio, subs, out_none, ws,
        aspect="9:16", hardsub_clean_mode="none", burn_subtitles=False, prefer_nvenc=False,
    )
    render_remake_mode_a_video(
        src_mp4, audio, subs, out_blur, ws,
        aspect="9:16", hardsub_clean_mode="blur_bottom", blur_height_ratio=0.16, blur_offset_ratio=0.0,
        burn_subtitles=True, subtitle_style="shorts_bold", top_hook_title="KẾT CỤC KHÔNG AI NGỜ",
        channel_watermark="PHIM GỌN", prefer_nvenc=False,
    )
    assert full_decode_ok(out_blur)[0]

    # Verify ASS file chunked the 12-word line into multiple punchy Shorts chunks!
    ass_txt = out_blur.with_suffix(".ass").read_text(encoding="utf-8")
    dlg_lines = [ln for ln in ass_txt.splitlines() if ln.startswith("Dialogue:")]
    assert len(dlg_lines) >= 2, f"Expected shorts_bold to chunk long sentence into >=2 cues, got {dlg_lines}"

    # Extract frame at t=0.5s and inspect the EXACT bottom hardsub strip of the centered 16:9 foreground (y=1195..1255 in 1080x1920)
    def _hardsub_zone_std(mp4_p: Path, png_p: Path) -> float:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "0.5", "-i", str(mp4_p), "-frames:v", "1", str(png_p)],
            check=True,
        )
        with Image.open(png_p) as im:
            assert im.size == (1080, 1920)
            # Centered 16:9 scaled to 1080x608 sits at y=656..1264; its bottom 12% sits at y=1192..1256!
            crop = np.asarray(im.crop((120, 1196, 960, 1252)).convert("L"), dtype=np.float32)
            return float(np.std(crop))

    std_unblurred = _hardsub_zone_std(out_none, tmp_path / "f_none.png")
    std_blurred = _hardsub_zone_std(out_blur, tmp_path / "f_blur.png")
    assert std_unblurred > 60.0, f"Expected high-contrast stripes in unblurred hardsub zone, got std={std_unblurred}"
    assert std_blurred < std_unblurred * 0.35, (
        f"blur_bottom failed to blur 16:9 hardsub inside 9:16! unblurred std={std_unblurred:.1f}, blurred std={std_blurred:.1f}"
    )


def test_nb01_multispeaker_f0_hints_prompt_and_role_dubbing_with_per_line_cache(tmp_path: Path):
    import numpy as np
    import soundfile as sf
    from studio_core import tts_vieneu
    from studio_core.gpt_bridge import estimate_segment_voice_hints, export_remake_translation_prompts

    # 1. Verify acoustic F0 pitch hints distinguish low (125Hz Nam) vs high (235Hz Nữ)
    sr = 16000
    t = np.linspace(0, 1.2, int(sr * 1.2), endpoint=False, dtype=np.float32)
    male_wave = 0.5 * np.sin(2 * np.pi * 125.0 * t) + 0.2 * np.sin(2 * np.pi * 250.0 * t)
    female_wave = 0.5 * np.sin(2 * np.pi * 235.0 * t) + 0.2 * np.sin(2 * np.pi * 470.0 * t)
    two_spk_wav = tmp_path / "two_spk_16k.wav"
    sf.write(str(two_spk_wav), np.concatenate([male_wave, female_wave]), sr, subtype="PCM_16")
    zh_segs = [
        {"id": 1, "start": 0.05, "end": 1.15, "text": "你去哪儿？"},
        {"id": 2, "start": 1.25, "end": 2.35, "text": "别管我！"},
    ]
    hints = estimate_segment_voice_hints(two_spk_wav, zh_segs)
    assert "Nam" in hints.get(1, ""), f"Expected Nam hint for 125Hz, got {hints}"
    assert "Nữ" in hints.get(2, ""), f"Expected Nữ hint for 235Hz, got {hints}"

    p_files = export_remake_translation_prompts(
        zh_segs, tmp_path / "ms_prompts", multi_speaker=True, voice_hints=hints
    )
    ptxt = p_files[0].read_text(encoding="utf-8")
    assert "QUY TẮC PHÂN VAI ĐA NHÂN VẬT" in ptxt
    assert "[NAM1]" in ptxt and "[NU1]" in ptxt and "[CAST_GIA: Thục Đoan]" in ptxt
    assert "giọng trầm/Nam" in ptxt and "giọng cao/Nữ" in ptxt

    # 2. End-to-end NB01 multi-speaker dubbing + dynamic [CAST_*] + clean subtitles + 1-line edit cache reuse!
    ws = init_test_workspace(tmp_path)
    CountingMockTTS.calls.clear()
    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell(
        "NB01*.ipynb",
        "Cấu hình Job Remake",
        env,
        {
            "MULTI_SPEAKER_MODE = False": "MULTI_SPEAKER_MODE = True",
            'ASPECT_RATIO = "9:16"': 'ASPECT_RATIO = "16:9"',
        },
    )
    try:
        job = env["JOB_DIR"]
        src_video = make_test_mp4(job / "input.mp4", seconds=6.0, color=(40, 60, 90))
        env["CKPT"].set_meta("source_video", str(src_video))
        srt_p = job / "translated_vi.srt"
        srt_p.write_text(
            "[CAST_GIA: Thục Đoan]\n"
            "[CAST_BOSS: Minh Đức]\n\n"
            "1\n00:00:00,000 --> 00:00:01,200\n[NAM1] Cô chạy đi đâu giữa đêm?\n\n"
            "2\n00:00:01,400 --> 00:00:02,600\n[NU1] Anh buông tôi ra ngay!\n\n"
            "3\n00:00:02,800 --> 00:00:04,000\n[GIA] Các cháu đừng cãi nhau nữa.\n\n"
            "4\n00:00:04,200 --> 00:00:05,400\n[BOSS] Đưa hồ sơ cho tôi.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)

        voices_called = {v for v, _ in CountingMockTTS.calls}
        assert voices_called == {"Hải Đăng", "Ngọc Huyền", "Thục Đoan", "Minh Đức"}, f"Got voices: {voices_called}"

        # Subtitles MUST be completely clean (zero [NAM1]/[NU1]/[GIA]/[BOSS] tags!)
        sub_texts = [s["text"] for s in env["aligned_subs"]]
        assert sub_texts == [
            "Cô chạy đi đâu giữa đêm?",
            "Anh buông tôi ra ngay!",
            "Các cháu đừng cãi nhau nữa.",
            "Đưa hồ sơ cho tôi.",
        ]
        srt_out = (job / f"{env['JOB_NAME']}_sub_vi.srt").read_text(encoding="utf-8")
        assert "[NAM1]" not in srt_out and "[NU1]" not in srt_out and "[BOSS]" not in srt_out
        assert full_decode_ok(env["out_mp4"])[0]

        # 3. Fix ONLY line 1 role ([NAM1] -> [NAM2]) -> ONLY 1 line re-synthesized (3 unchanged lines hit cache!)
        CountingMockTTS.calls.clear()
        srt_p.write_text(
            "[CAST_GIA: Thục Đoan]\n"
            "[CAST_BOSS: Minh Đức]\n\n"
            "1\n00:00:00,000 --> 00:00:01,200\n[NAM2] Cô chạy đi đâu giữa đêm?\n\n"
            "2\n00:00:01,400 --> 00:00:02,600\n[NU1] Anh buông tôi ra ngay!\n\n"
            "3\n00:00:02,800 --> 00:00:04,000\n[GIA] Các cháu đừng cãi nhau nữa.\n\n"
            "4\n00:00:04,200 --> 00:00:05,400\n[BOSS] Đưa hồ sơ cho tôi.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS):
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)

        assert len(CountingMockTTS.calls) == 1, f"Expected ONLY 1 re-synthesized line, got {CountingMockTTS.calls}"
        assert CountingMockTTS.calls[0] == ("Quang Sơn", "Cô chạy đi đâu giữa đêm?")
    finally:
        env["CKPT"].release_lock()


def test_nb01_polish_colon_role_cleanup_qa_linter_horror_fx_and_16x9_hook_guard(tmp_path: Path):
    from studio_core import tts_vieneu
    from studio_core.gpt_bridge import export_remake_translation_prompts
    from studio_core.script_parser import extract_speaker_and_text, lint_remake_srt
    from studio_core.video_renderer import _build_top_hook_filters

    # 1. Tolerant speaker tag parsing: strips accidental colon, hyphen, and internal space
    assert extract_speaker_and_text("[NAM1]: Cô đi đâu?") == ("nam1", "Cô đi đâu?")
    assert extract_speaker_and_text("[NAM 1] - Dừng lại ngay!") == ("nam1", "Dừng lại ngay!")
    assert extract_speaker_and_text("[WHISPER]: Mở cửa đi.") == ("whisper", "Mở cửa đi.")

    # 2. Remake SRT QA linter catches leftover CJK, stage notes, unknown role, and truncation
    zh_ref = [{"id": i, "start": i * 1.0, "end": i * 1.0 + 0.8, "text": "你好"} for i in range(1, 15)]
    bad_vi = [
        {"id": 1, "start": 0.0, "end": 1.0, "text": "[UNKNOWN] Còn chữ 谢谢观看 chưa dịch."},
        {"id": 2, "start": 1.2, "end": 2.2, "text": "[NAM1] Thật không đấy? (cười lớn)"},
    ]
    warns = lint_remake_srt(bad_vi, {"narrator": "Hải Đăng", "nam1": "Hải Đăng"}, segments_zh=zh_ref)
    w_txt = "\n".join(warns)
    assert "ít hơn rõ rệt" in w_txt
    assert "sót chữ tiếng Trung" in w_txt
    assert "cười lớn" in w_txt
    assert "unknown" in w_txt

    # 3. Prompts include dedicated kinh_di & tu_tien rules + Whisper hallucination filtering
    sample_zh = [{"id": 1, "start": 0.0, "end": 2.0, "text": "炼气一层"}]
    p_kd = export_remake_translation_prompts(sample_zh, tmp_path / "p_kd", style="kinh_di", multi_speaker=True)[0].read_text(encoding="utf-8")
    p_tt = export_remake_translation_prompts(sample_zh, tmp_path / "p_tt", style="tu_tien", multi_speaker=False)[0].read_text(encoding="utf-8")
    assert "[WHISPER]" in p_kd and "[RADIO]" in p_kd and "谢谢观看" in p_kd
    assert "Trúc Cơ" in p_tt and "VÍ DỤ ĐỊNH DẠNG SRT 1 GIỌNG" in p_tt

    # 4. Top hook banner is strictly 9:16-only (NEVER overlays horizontal 16:9 video!)
    ws = init_test_workspace(tmp_path)
    assert _build_top_hook_filters("ĐỪNG MỞ CỬA", ws, aspect="16:9") == []
    assert len(_build_top_hook_filters("ĐỪNG MỞ CỬA", ws, aspect="9:16")) >= 1

    # 5. End-to-end NB01 horror film run: [WHISPER]/[RADIO]/dark_room_fx + horror music bed selection
    CountingMockTTS.calls.clear()
    fx_calls = []
    orig_apply_fx = tts_vieneu.apply_voice_fx

    def spy_apply_fx(*args, **kwargs):
        fx_calls.append(kwargs)
        return orig_apply_fx(*args, **kwargs)

    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell(
        "NB01*.ipynb",
        "Cấu hình Job Remake",
        env,
        {
            'TRANSLATION_STYLE = "Review phim cuốn hút (review_cuon)"': 'TRANSLATION_STYLE = "Phim AI kinh dị / Quái đàm (kinh_di)"',
            'ASPECT_RATIO = "9:16"': 'ASPECT_RATIO = "16:9"',
        },
    )
    try:
        job = env["JOB_DIR"]
        src_video = make_test_mp4(job / "input.mp4", seconds=4.5, color=(20, 25, 35))
        env["CKPT"].set_meta("source_video", str(src_video))
        (job / "translated_vi.srt").write_text(
            "[HOOK: KHÔNG ĐƯỢC ĐÈ LÊN 16:9]\n"
            "[MUSIC: starter_heavy_horror_drone.wav]\n\n"
            "1\n00:00:00,000 --> 00:00:01,200\nĐêm khuya căn phòng bỗng lạnh toát.\n\n"
            "2\n00:00:01,400 --> 00:00:02,600\n[WHISPER]: Mở cửa đi.\n\n"
            "3\n00:00:02,800 --> 00:00:04,000\n[RADIO]: Cảnh báo không được quay đầu.\n",
            encoding="utf-8",
        )
        with patch.object(tts_vieneu, "VieNeuEngine", CountingMockTTS), patch.object(
            tts_vieneu, "apply_voice_fx", side_effect=spy_apply_fx
        ):
            exec_notebook_cell("NB01*.ipynb", "Bước 2: Lồng Tiếng Việt", env)
            exec_notebook_cell("NB01*.ipynb", "Bước 3: Thay Nhạc Nền Sạch", env)

        assert env["srt_qa_warnings"] == []
        assert any(c.get("dark_room_fx") is True for c in fx_calls)
        assert any(c.get("whisper_fx") is True for c in fx_calls)
        assert any(c.get("radio_fx") is True for c in fx_calls)
        assert env["clean_music"].name == "starter_heavy_horror_drone.wav"
        assert [s["text"] for s in env["aligned_subs"]] == [
            "Đêm khuya căn phòng bỗng lạnh toát.",
            "Mở cửa đi.",
            "Cảnh báo không được quay đầu.",
        ]
        assert full_decode_ok(env["out_mp4"])[0]
    finally:
        env["CKPT"].release_lock()


def test_all_notebooks_colab_param_metadata_is_valid_json():
    import json
    import re
    from conftest import FACTORY_ROOT

    nb_dir = FACTORY_ROOT / "notebooks"
    checked = 0
    for nb_path in sorted(nb_dir.glob("*.ipynb")):
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        for ci, cell in enumerate(nb["cells"]):
            if cell.get("cell_type") != "code":
                continue
            for li, ln in enumerate("".join(cell.get("source", [])).splitlines(), 1):
                if "#@param" not in ln:
                    continue
                part = ln.split("#@param", 1)[1].strip()
                assert "'" not in part, f"{nb_path.name} C{ci} L{li}: single quote in #@param breaks Colab: {ln}"
                for blk in re.findall(r"\{[^{}]*\}", part):
                    jsonish = re.sub(r'([{\[,]\s*)([A-Za-z_][A-Za-z0-9_-]*)(\s*:)', r'\1"\2"\3', blk)
                    json.loads(jsonish)
                    checked += 1
    assert checked >= 50


def test_nb01_step1_passes_numpy_float32_to_whisper_bypassing_pyav(tmp_path: Path):
    import sys
    from types import SimpleNamespace
    import numpy as np
    from studio_core import tts_vieneu  # noqa: F401 - ensure imported before patch.dict(sys.modules)

    ws = init_test_workspace(tmp_path)
    env = {"ROOT": ws, "HW": {"cuda": False, "nvenc": False}}
    exec_notebook_cell("NB01*.ipynb", "Cấu hình Job Remake", env)
    received_inputs = []

    class CaptureWhisper:
        def __init__(self, *_, **__):
            pass

        def transcribe(self, audio, *_, **__):
            received_inputs.append(audio)
            return ([SimpleNamespace(start=0.0, end=1.2, text="你好")], {})

    try:
        job = env["JOB_DIR"]
        make_test_mp4(job / "input.mp4", seconds=1.6, freq=320.0)
        with patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=CaptureWhisper)}):
            exec_notebook_cell("NB01*.ipynb", "Bước 1: Chép lời tiếng Trung", env)
        assert len(received_inputs) == 1
        arr = received_inputs[0]
        assert isinstance(arr, np.ndarray) and arr.dtype == np.float32 and arr.ndim == 1
        assert len(arr) > 16000

        # Also verify graceful CPU fallback if CUDA raises libcublas.so.12 RuntimeError!
        seen_devices = []

        class CublasFailWhisper:
            def __init__(self, _model, device="cpu", compute_type="int8"):
                self.device = device
                seen_devices.append((device, compute_type))

            def transcribe(self, audio, *_, **__):
                if self.device == "cuda":
                    raise RuntimeError("Library libcublas.so.12 is not found or cannot be loaded")
                return ([SimpleNamespace(start=0.0, end=1.2, text="你好")], {})

        env["HW"]["cuda"] = True
        with patch.dict(sys.modules, {"faster_whisper": SimpleNamespace(WhisperModel=CublasFailWhisper)}):
            exec_notebook_cell(
                "NB01*.ipynb",
                "Bước 1: Chép lời tiếng Trung",
                env,
                {"FORCE_RERUN_ASR = False": "FORCE_RERUN_ASR = True", "CALIBRATE_VOICE_SPEED = True": "CALIBRATE_VOICE_SPEED = False"},
            )
        assert ("cuda", "float16") in seen_devices and ("cpu", "int8") in seen_devices
    finally:
        env["CKPT"].release_lock()


def test_custom_mp3_voice_clone_auto_converts_and_clear_missing_error(tmp_path: Path):
    import pytest
    from studio_core.tts_vieneu import VieNeuEngine

    samples_dir = tmp_path / "assets" / "voice_samples"
    samples_dir.mkdir(parents=True)
    # Create a real .mp3 voice sample via FFmpeg
    raw_wav = make_tone_wav(tmp_path / "voice_src.wav", seconds=2.0, freq=220.0)
    mp3_path = samples_dir / "GiongAI.mp3"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_wav), "-b:a", "128k", str(mp3_path)],
        check=True,
    )

    added = []

    class FakeTTS:
        def add_voice(self, name, path):
            added.append((name, Path(path)))

    eng = object.__new__(VieNeuEngine)
    eng.tts = FakeTTS()
    eng.registered_clones = {}

    # 1. Case-insensitive lookup + automatic .mp3 -> clean .wav conversion before add_voice()!
    v_name, v_ref = eng.resolve_voice("giongai.mp3", samples_dir)
    assert v_name == "clone_giongai"
    assert v_ref is not None and v_ref.endswith(".wav") and Path(v_ref).exists()
    assert len(added) == 1 and added[0][1].suffix == ".wav"

    # 2. Missing audio file gives clear Vietnamese FileNotFoundError instead of passing filename as preset!
    with pytest.raises(FileNotFoundError, match="assets/voice_samples"):
        eng.resolve_voice("KhongTonTai.mp3", samples_dir)


def test_demucs_low_ram_chunking_flags_and_sigkill_fallback_to_low_original(tmp_path: Path):
    import shutil
    import tempfile
    from studio_core import audio_mixer
    from studio_core.colab_env import probe_duration

    src_mp4 = make_test_mp4(tmp_path / "long_clip.mp4", seconds=3.2, freq=440.0, with_audio=True)
    real_run = subprocess.run
    seen_cmds = []

    def fake_chunked_demucs(cmd, *args, **kwargs):
        if cmd and "demucs" in str(cmd[0]).lower():
            seen_cmds.append(list(cmd))
            out_dir = Path(cmd[cmd.index("-o") + 1])
            in_wav = Path(cmd[-1])
            stem_dir = out_dir / "htdemucs" / in_wav.stem
            stem_dir.mkdir(parents=True, exist_ok=True)
            # Copy chunk input as simulated no_vocals.wav
            shutil.copy2(in_wav, stem_dir / "no_vocals.wav")
            return subprocess.CompletedProcess(cmd, 0)
        return real_run(cmd, *args, **kwargs)

    # 1. Verify multi-chunk slicing + local temp staging + low-RAM flags + real FFmpeg concat
    out_chunked = tmp_path / "out_dir" / "bed_chunked.wav"
    with patch.object(audio_mixer.shutil, "which", return_value="demucs"), \
            patch.object(audio_mixer.subprocess, "run", side_effect=fake_chunked_demucs):
        bed_p, actual_mode = audio_mixer.extract_original_audio_bed(
            src_mp4, out_chunked, mode="demucs_sfx_bed", has_cuda=True, demucs_chunk_sec=1.2
        )

    assert actual_mode == "demucs_sfx_bed"
    assert bed_p == out_chunked and out_chunked.exists()
    assert len(seen_cmds) >= 3, f"Expected >=3 chunks for 3.2s audio with 1.2s chunk_sec, got {len(seen_cmds)}"
    for cmd in seen_cmds:
        assert "--segment" in cmd and cmd[cmd.index("--segment") + 1] == "7"
        assert "--shifts" in cmd and cmd[cmd.index("--shifts") + 1] == "0"
        assert "-j" in cmd and cmd[cmd.index("-j") + 1] == "1"
        out_arg = Path(cmd[cmd.index("-o") + 1]).resolve()
        # Must stage in system local temp dir, NOT in Drive/out_dir
        assert str(out_arg).startswith(str(Path(tempfile.gettempdir()).resolve()))
    assert abs(probe_duration(out_chunked, strict=True) - 3.2) < 0.35

    # 2. Verify Linux OOM Killer SIGKILL (-9) cleanly falls back to low_original instead of crashing Step 3
    def fake_sigkill_demucs(cmd, *args, **kwargs):
        if cmd and "demucs" in str(cmd[0]).lower():
            raise subprocess.CalledProcessError(-9, cmd)
        return real_run(cmd, *args, **kwargs)

    out_fallback = tmp_path / "out_dir" / "bed_oom_fallback.wav"
    with patch.object(audio_mixer.shutil, "which", return_value="demucs"), \
            patch.object(audio_mixer.subprocess, "run", side_effect=fake_sigkill_demucs):
        bed_fb, mode_fb = audio_mixer.extract_original_audio_bed(
            src_mp4, out_fallback, mode="demucs_sfx_bed", has_cuda=True
        )

    assert mode_fb == "low_original"
    assert bed_fb == out_fallback and out_fallback.exists()
    assert abs(probe_duration(out_fallback, strict=True) - 3.2) < 0.35


def test_nvenc_probe_uses_turing_safe_256x256_and_progress_ffmpeg_works(tmp_path: Path, capsys):
    import pytest
    from studio_core import colab_env

    probed_cmds = []

    def fake_nvenc_ok(cmd, *args, **kwargs):
        probed_cmds.append(list(cmd))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    with patch.object(colab_env.shutil, "which", return_value="ffmpeg"), \
            patch.object(colab_env.subprocess, "run", side_effect=fake_nvenc_ok):
        assert colab_env.detect_nvenc() is True
    assert probed_cmds and any("256x256" in tok for tok in probed_cmds[0])
    assert not any("64x64" in tok for tok in probed_cmds[0])

    # Real FFmpeg progress run + error propagation check
    out_wav = tmp_path / "prog.wav"
    colab_env.run_ffmpeg_with_progress(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.2", str(out_wav)],
        total_dur_sec=1.2,
        desc="TestProgress",
        interval_sec=0.0,
    )
    assert out_wav.exists() and out_wav.stat().st_size > 1000

    with pytest.raises(colab_env.FFmpegExecutionError):
        colab_env.run_ffmpeg_with_progress(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp_path / "missing.mp4"), str(tmp_path / "x.mp4")],
            total_dur_sec=1.0,
            desc="FailProgress",
        )


def test_asr_aligner_viterbi_ctc_and_acoustic_snap_fixes_early_zero_start():
    from types import SimpleNamespace
    import numpy as np
    from studio_core.asr_aligner import (
        _viterbi_ctc_align,
        extract_whisper_word_refined_segments,
        snap_segments_to_voice_activity,
    )

    # 1. Word-refined Whisper extractor uses words[0].start instead of coarse chunk 0.0
    fake_raw = [
        SimpleNamespace(
            start=0.0,
            end=5.0,
            text="你好世界",
            words=[
                SimpleNamespace(word="你好", start=2.45, end=3.10),
                SimpleNamespace(word="世界", start=3.12, end=3.95),
            ],
        )
    ]
    refined = extract_whisper_word_refined_segments(fake_raw)
    assert len(refined) == 1
    assert abs(refined[0]["start"] - 2.45) < 0.01 and abs(refined[0]["end"] - 3.95) < 0.01

    # 2. Pure NumPy Viterbi CTC forced alignment locates exact character frame spans
    T, V = 60, 10
    lp = np.full((T, V), -12.0, dtype=np.float64)
    lp[:, 0] = -0.05  # blank dominant everywhere
    # Place 3 Hanzi tokens [3, 5, 7] at frames [20..24], [28..31], [35..39]
    lp[20:25, 0] = -8.0; lp[20:25, 3] = -0.05
    lp[28:32, 0] = -8.0; lp[28:32, 5] = -0.05
    lp[35:40, 0] = -8.0; lp[35:40, 7] = -0.05
    spans = _viterbi_ctc_align(lp, [3, 5, 7], blank_id=0)
    assert spans is not None and len(spans) == 3
    assert spans[0][0] == 20 and spans[-1][1] == 40

    # 3. Acoustic Onset/Offset Snap fixes early 0.000 start & trailing silence on 6s waveform
    sr = 16000
    wave = np.zeros(sr * 6, dtype=np.float32)
    t = np.arange(int(sr * 1.5), dtype=np.float32) / sr
    wave[int(sr * 2.5) : int(sr * 4.0)] = 0.35 * np.sin(2.0 * np.pi * 220.0 * t)
    bad_segs = [{"id": 1, "start": 0.0, "end": 5.2, "text": "你好吗"}]
    snapped, stats = snap_segments_to_voice_activity(wave, bad_segs, sr=sr)
    assert stats["trimmed_starts"] == 1 and stats["trimmed_ends"] == 1
    assert 2.38 <= snapped[0]["start"] <= 2.55, f"Expected start snapped near 2.5s, got {snapped[0]}"
    assert 3.95 <= snapped[0]["end"] <= 4.15, f"Expected end snapped near 4.0s, got {snapped[0]}"


def test_selective_vocal_masking_mutes_chinese_speech_but_preserves_horror_screams(tmp_path: Path):
    import numpy as np
    import soundfile as sf
    from studio_core.audio_mixer import build_selective_sfx_bed

    sr = 48000
    n = sr * 6
    t = np.arange(n, dtype=np.float32) / sr
    # Quiet ambience in no_vocals (0.04 amp) + loud vocal track (0.60 amp) across all 6s
    nv_wave = np.column_stack([0.04 * np.sin(2 * np.pi * 110 * t)] * 2)
    vc_wave = np.column_stack([0.60 * np.sin(2 * np.pi * 520 * t)] * 2)

    nv_path = tmp_path / "no_vocals.wav"
    vc_path = tmp_path / "vocals.wav"
    out_path = tmp_path / "selective.wav"
    sf.write(str(nv_path), nv_wave, sr, subtype="PCM_16")
    sf.write(str(vc_path), vc_wave, sr, subtype="PCM_16")

    # Chinese speech is ONLY at 1.0..2.5s; horror scream is at 3.5..5.0s (outside speech_intervals)
    build_selective_sfx_bed(nv_path, vc_path, speech_intervals=[(1.0, 2.5)], out_wav=out_path)
    assert out_path.exists()
    out_wave, out_sr = sf.read(str(out_path), dtype="float32")
    assert out_sr == sr and len(out_wave) == n

    rms_speech = float(np.sqrt(np.mean(out_wave[int(1.25 * sr) : int(2.25 * sr)] ** 2)))
    rms_scream = float(np.sqrt(np.mean(out_wave[int(3.75 * sr) : int(4.75 * sr)] ** 2)))
    assert rms_speech < 0.06, f"Chinese speech interval must be muted (got RMS={rms_speech:.3f})"
    assert rms_scream > 0.35, f"Horror scream outside speech interval must be preserved (got RMS={rms_scream:.3f})"


def test_remake_parallel_two_stream_render_and_missing_srt_spot_linter(tmp_path: Path):
    from studio_core.colab_env import probe_duration
    from studio_core.script_parser import lint_remake_srt
    from studio_core.video_renderer import render_remake_mode_a_video

    ws = init_test_workspace(tmp_path)
    src_mp4 = make_test_mp4(tmp_path / "src_parallel.mp4", seconds=3.6, freq=330.0)
    mix_wav = make_tone_wav(tmp_path / "mix_parallel.wav", seconds=3.6, freq=260.0)
    subs = [
        {"start": 0.2, "end": 1.3, "text": "Nửa đầu khung hình kinh dị."},
        {"start": 2.1, "end": 3.2, "text": "Nửa sau xuất hiện bóng đen."},
    ]
    out_mp4 = tmp_path / "out_parallel_16x9.mp4"
    render_remake_mode_a_video(
        source_video=src_mp4,
        mixed_audio_wav=mix_wav,
        sub_segments=subs,
        out_mp4=out_mp4,
        workspace_root=ws,
        aspect="16:9",
        hardsub_clean_mode="blur_bottom",
        burn_subtitles=True,
        prefer_nvenc=False,
        parallel_workers=2,
        parallel_min_dur_sec=2.0,
    )
    assert out_mp4.exists()
    assert full_decode_ok(out_mp4)[0]
    assert abs(probe_duration(out_mp4, strict=True) - 3.6) < 0.45

    # Verify upgraded lint_remake_srt flags exact missing Chinese timestamp spots
    zh_segs = [
        {"id": 1, "start": 1.0, "end": 3.0, "text": "前面有个人影"},
        {"id": 2, "start": 10.0, "end": 12.5, "text": "别回头快跑啊"},
        {"id": 3, "start": 20.0, "end": 22.0, "text": "啊！"},  # short scream <=2 chars intentionally skipped
    ]
    vi_segs = [{"id": 1, "start": 1.0, "end": 3.0, "text": "Phía trước có một bóng người."}]
    warns = lint_remake_srt(vi_segs, {"narrator": "Hải Đăng"}, segments_zh=zh_segs)
    joined = "\n".join(warns)
    assert "#2" in joined and "00:10" in joined, f"Expected exact missing spot #2 (00:10), got: {warns}"
    assert "#3" not in joined, f"Short scream #3 should not be flagged as missing dialogue: {warns}"


def test_bilibili_logo_and_top_disclaimer_delogo_toggles_erase_only_target_regions(tmp_path: Path):
    import numpy as np
    from PIL import Image, ImageDraw
    from studio_core.video_renderer import render_remake_mode_a_video

    ws = init_test_workspace(tmp_path)
    W, H = 640, 360
    # Build dark background with 3 bright white markers:
    # 1) Bilibili logo position (un-mirrored top-left -> becomes top-right after hflip)
    # 2) Top disclaimer position (un-mirrored top-right -> becomes top-left after hflip)
    # 3) Untouched middle-top reference patch at x=73% (after hflip -> x=27%? No, put at x=26% unflipped -> x=74% flipped!)
    img = Image.new("RGB", (W, H), (25, 28, 22))
    dr = ImageDraw.Draw(img)
    # Unflipped top-left logo (will flip to x=83%..97%, y=3%..8%)
    dr.rectangle([int(W * 0.03), int(H * 0.03), int(W * 0.16), int(H * 0.08)], fill=(255, 255, 255))
    # Unflipped top-right disclaimer (will flip to x=2%..62%, y=2%..5%)
    dr.rectangle([int(W * 0.38), int(H * 0.025), int(W * 0.98), int(H * 0.05)], fill=(255, 255, 255))
    # Unflipped untouched gap marker at x=23%..29% (will flip to x=71%..77%, right between disclaimer 66% and logo 81.8%!)
    dr.rectangle([int(W * 0.23), int(H * 0.025), int(W * 0.29), int(H * 0.06)], fill=(255, 255, 255))

    src_png = tmp_path / "bili_frame.png"
    img.save(src_png)
    src_mp4 = tmp_path / "bili_src.mp4"
    wav_p = make_tone_wav(tmp_path / "bili_mix.wav", seconds=1.0, freq=260.0)
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-t", "1.0", "-i", str(src_png),
            "-i", str(wav_p), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src_mp4),
        ],
        check=True,
    )

    out_clean = tmp_path / "bili_cleaned.mp4"
    render_remake_mode_a_video(
        source_video=src_mp4,
        mixed_audio_wav=wav_p,
        sub_segments=[],
        out_mp4=out_clean,
        workspace_root=ws,
        aspect="16:9",
        hardsub_clean_mode="none",
        mirror_horizontal=True,
        burn_subtitles=False,
        prefer_nvenc=False,
        clean_bilibili_logo=True,
        clean_top_disclaimer=True,
    )
    assert out_clean.exists()
    out_png = tmp_path / "bili_out_frame.png"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(out_clean), "-vframes", "1", str(out_png)],
        check=True,
    )
    arr = np.array(Image.open(out_png).convert("L"))
    oH, oW = arr.shape
    logo_mean = float(arr[int(oH * 0.035) : int(oH * 0.075), int(oW * 0.85) : int(oW * 0.96)].mean())
    disc_mean = float(arr[int(oH * 0.028) : int(oH * 0.048), int(oW * 0.05) : int(oW * 0.60)].mean())
    gap_mean = float(arr[int(oH * 0.030) : int(oH * 0.055), int(oW * 0.72) : int(oW * 0.76)].mean())

    assert logo_mean < 60.0, f"Bilibili logo region must be cleanly erased by delogo (mean={logo_mean:.1f})"
    assert disc_mean < 60.0, f"Top Chinese disclaimer region must be cleanly erased by delogo (mean={disc_mean:.1f})"
    assert gap_mean > 200.0, f"Untouched gap between disclaimer and logo must stay intact (mean={gap_mean:.1f})"
