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
    assert len(pack) == 35
    assert len(STARTER_HORROR_SFX_NAMES) == 24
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
