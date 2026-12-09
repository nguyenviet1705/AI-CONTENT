"""Động cơ dựng video tự động bằng FFmpeg GPU NVENC cho cả 3 luồng (Horror / Remake A / Audiobook)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .colab_env import (
    attempt_temp_dir,
    find_font,
    get_video_encoder_args,
    probe_duration,
    run_ffmpeg,
    staged_output,
)
from .script_parser import fmt_yt_time


# ==============================================================================
# 1. CHUYỂN SRT -> ASS ĐẸP (FONT BeVietnamPro CHO TIẾNG VIỆT KHÔNG LỖI DẤU)
# ==============================================================================

def _fmt_ass_time(seconds: float) -> str:
    cs = max(0, int(round(seconds * 100)))
    h = cs // 360000
    cs %= 360000
    m = cs // 6000
    cs %= 6000
    s = cs // 100
    cs %= 100
    return f"{h:d}:{m:02d}:{s:02d}.{cs:02d}"


def build_ass_subtitles(
    segments: List[Dict[str, Any]],
    out_ass: Path,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
    font_name: str = "Be Vietnam Pro",
    font_size: int = 58,
    margin_v: int = 240,
    box_bg: bool = True,
) -> Path:
    """Tạo file phụ đề .ass đẹp, hỗ trợ dấu tiếng Việt sắc nét cho cả 9:16 và 16:9."""
    out_ass = Path(out_ass)
    out_ass.parent.mkdir(parents=True, exist_ok=True)
    border_style = 4 if box_bg else 1
    back_color = "&H90000000" if box_bg else "&H80000000"
    outline = 3.5 if not box_bg else 2.0

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,{back_color},-1,0,0,0,100,100,0,0,{border_style},{outline},2,2,55,55,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for seg in segments:
        txt = str(seg.get("text", "")).replace("\n", " ").replace("{", "(").replace("}", ")").strip()
        if not txt:
            continue
        st = _fmt_ass_time(float(seg["start"]))
        en = _fmt_ass_time(float(seg["end"]))
        lines.append(f"Dialogue: 0,{st},{en},Default,,0,0,0,,{txt}")

    out_ass.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_ass


def _escape_ffmpeg_path(p: Path) -> str:
    return str(p.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _escape_drawtext(text: str) -> str:
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "")
        .replace("%", "\\%")
        .strip()
    )


def _build_channel_watermark_filter(
    channel_watermark: str,
    workspace_root: Path,
    font_name: str = "",
    position: str = "top_right",
    fontsize: int = 28,
    opacity: float = 0.72,
    accent_hex: str = "0xFFFFFF",
) -> Optional[str]:
    """Tạo filter drawtext tinh tế hiển thị tên kênh ở góc video với font thương hiệu đẹp, không che nội dung."""
    wm = str(channel_watermark or "").strip()
    if not wm or wm.lower() == "none":
        return None
    font_path = find_font(workspace_root, bold=True, preferred_name=font_name)
    if not font_path:
        return None
    fp = _escape_ffmpeg_path(font_path)
    safe_wm = _escape_drawtext(wm)
    if not safe_wm:
        return None

    margin_x, margin_y = 34, 28
    pos = str(position or "top_right").strip().lower()
    if pos == "top_left":
        x_expr, y_expr = f"{margin_x}", f"{margin_y}"
    elif pos == "bottom_left":
        x_expr, y_expr = f"{margin_x}", f"h-th-{margin_y}"
    elif pos == "bottom_right":
        x_expr, y_expr = f"w-tw-{margin_x}", f"h-th-{margin_y}"
    else:  # top_right (mặc định — tránh đụng góc trái CCTV & phụ đề dưới)
        x_expr, y_expr = f"w-tw-{margin_x}", f"{margin_y}"

    alpha = max(0.25, min(1.0, float(opacity)))
    return (
        f"drawtext=fontfile='{fp}':text='{safe_wm}':"
        f"fontcolor={accent_hex}@{alpha:.2f}:fontsize={fontsize}:"
        f"x={x_expr}:y={y_expr}:"
        f"shadowcolor=black@0.85:shadowx=2:shadowy=2:"
        f"borderw=1:bordercolor=black@0.50:"
        f"box=1:boxcolor=black@0.28:boxborderw=10"
    )


def _concat_entry(p: Path) -> str:
    escaped = str(p.resolve()).replace("'", "'\\''")
    return f"file '{escaped}'"


# ==============================================================================
# 2. LUỒNG 2: DỰNG VIDEO KINH DỊ POV (SLOW ZOOM + FILM GRAIN/CCTV + COMPILATION)
# ==============================================================================

def render_horror_video(
    scene_timeline: List[Dict[str, Any]],
    audio_wav: Path,
    out_mp4: Path,
    workspace_root: Path,
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    overlay_mode: str = "film_grain",  # 'none' | 'film_grain' | 'cctv'
    cctv_label: str = "CAM-04  B2-PARKING",
    prefer_nvenc: bool = True,
    channel_watermark: str = "",
    watermark_font: str = "PlayfairDisplay-Bold.ttf",
    watermark_position: str = "top_right",
    watermark_opacity: float = 0.72,
) -> Path:
    """Dựng video kinh dị 16:9 (staging theo attempt + probe trước khi replace master)."""
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    enc_args = get_video_encoder_args(prefer_nvenc=prefer_nvenc, crf=20)
    font_path = find_font(workspace_root, bold=True)
    wm_filter = _build_channel_watermark_filter(
        channel_watermark=channel_watermark,
        workspace_root=workspace_root,
        font_name=watermark_font,
        position=watermark_position,
        fontsize=26,
        opacity=watermark_opacity,
        accent_hex="0xF2EDE4",
    )

    with attempt_temp_dir(out_mp4.parent, prefix="horror_clips") as tmp_dir:
        clip_paths: List[Path] = []
        for idx, sc in enumerate(scene_timeline):
            img_path = Path(sc["image_path"])
            dur = max(1.0, float(sc["duration"]))
            frames = max(fps, int(round(dur * fps)))
            clip_out = tmp_dir / f"scene_{idx:02d}.mp4"

            zoom_step = 0.08 / max(1, frames)
            if idx % 2 == 0:
                zp = f"zoompan=z='min(zoom+{zoom_step:.7f},1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"
            else:
                zp = f"zoompan=z='if(lte(on,1),1.08,max(1.00,zoom-{zoom_step:.7f}))':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}"

            vfilters = [
                f"scale={width * 2}:{height * 2}:force_original_aspect_ratio=increase,crop={width * 2}:{height * 2}",
                zp,
                "vignette=PI/4",
                f"fade=t=in:st=0:d=0.9,fade=t=out:st={max(0.2, dur - 0.9):.3f}:d=0.9",
            ]
            if overlay_mode == "film_grain":
                vfilters.append("noise=alls=7:allf=t+u,eq=contrast=1.04:brightness=-0.02")
            elif overlay_mode == "cctv":
                vfilters.append("noise=alls=11:allf=t+u,hue=s=0.35,eq=contrast=1.12")
                if font_path:
                    fp = _escape_ffmpeg_path(font_path)
                    vfilters.append(
                        f"drawtext=fontfile='{fp}':text='● REC  {cctv_label}':"
                        f"fontcolor=white@0.85:fontsize=24:x=36:y=28:box=1:boxcolor=black@0.45:boxborderw=8"
                    )
            if wm_filter:
                vfilters.append(wm_filter)

            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-i", str(img_path),
                "-vf", ",".join(vfilters),
                "-t", f"{dur:.3f}",
                *enc_args,
                "-an", str(clip_out),
            ]
            run_ffmpeg(cmd, f"HorrorScene_{idx:02d}")
            clip_paths.append(clip_out)

        concat_file = tmp_dir / "clips.txt"
        concat_file.write_text("\n".join(_concat_entry(p) for p in clip_paths), encoding="utf-8")

        with staged_output(out_mp4, kind="mp4", expect_video=True, expect_audio=True) as staged_mp4:
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_file),
                "-i", str(audio_wav),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(staged_mp4),
            ]
            run_ffmpeg(cmd, "HorrorFinalMux")

    print(f"[VIDEO] ✓ Đã xuất video Kinh Dị hoàn chỉnh: {out_mp4} ({probe_duration(out_mp4)/60:.1f} phút)")
    return out_mp4


def build_compilation_video(
    episode_mp4s: List[Tuple[str, Path]],
    out_mp4: Path,
    chapters_txt: Path,
) -> Path:
    """Ghép 4–5 tập kinh dị thành 1 video Tổng hợp 45–60 phút (staging MP4 bảo toàn file cũ)."""
    out_mp4 = Path(out_mp4)
    chapters_txt = Path(chapters_txt)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    chapter_lines = []
    cursor = 0.0

    for title, mp4 in episode_mp4s:
        mp4 = Path(mp4)
        if not mp4.exists():
            continue
        dur = probe_duration(mp4, strict=True)
        chapter_lines.append(f"{fmt_yt_time(cursor)} {title}")
        cursor += dur
        lines.append(_concat_entry(mp4))

    if not lines:
        raise ValueError("Không có file MP4 hợp lệ để ghép Compilation.")

    with attempt_temp_dir(out_mp4.parent, prefix="compilation") as tmp_dir:
        concat_file = tmp_dir / "concat.txt"
        concat_file.write_text("\n".join(lines), encoding="utf-8")

        with staged_output(out_mp4, kind="mp4", expect_video=True, expect_audio=True) as staged_mp4:
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_file),
                "-c", "copy", "-movflags", "+faststart",
                str(staged_mp4),
            ]
            run_ffmpeg(cmd, "BuildCompilation")

    chapters_txt.write_text("\n".join(chapter_lines) + "\n", encoding="utf-8")
    print(f"[COMPILATION] ✓ Đã ghép {len(lines)} tập ({cursor/60:.1f} phút) + xuất {chapters_txt.name}")
    return out_mp4


# ==============================================================================
# 3. LUỒNG 1: DỰNG VIDEO REMAKE TRUNG QUỐC — CHẾ ĐỘ A (TRANSFORMATIVE REMAKE)
# ==============================================================================

def render_remake_mode_a_video(
    source_video: Path,
    mixed_audio_wav: Path,
    sub_segments: List[Dict[str, Any]],
    out_mp4: Path,
    workspace_root: Path,
    aspect: str = "9:16",
    hardsub_clean_mode: str = "blur_bottom",
    blur_height_ratio: float = 0.16,
    channel_watermark: str = "",
    mirror_horizontal: bool = False,
    burn_subtitles: bool = True,
    prefer_nvenc: bool = True,
    watermark_font: str = "BeVietnamPro-Bold.ttf",
    watermark_position: str = "top_right",
    watermark_opacity: float = 0.68,
) -> Path:
    """Biến đổi video nguồn (Chế độ A) với staging & probe bảo toàn master cũ."""
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    enc_args = get_video_encoder_args(prefer_nvenc=prefer_nvenc, crf=20)
    font_path = find_font(workspace_root, bold=True)
    fonts_dir = font_path.parent if font_path else Path("/usr/share/fonts")

    if aspect == "9:16":
        tw, th = 1080, 1920
        sub_size, margin_v = 56, 260
    else:
        tw, th = 1920, 1080
        sub_size, margin_v = 52, 75

    ass_path = out_mp4.with_suffix(".ass")
    if burn_subtitles and sub_segments:
        build_ass_subtitles(
            sub_segments, ass_path,
            play_res_x=tw, play_res_y=th,
            font_size=sub_size, margin_v=margin_v, box_bg=True,
        )

    fc_parts: List[str] = []
    prep_filters: List[str] = []

    if hardsub_clean_mode == "crop_zoom":
        keep_h = max(0.75, 1.0 - blur_height_ratio)
        prep_filters.append(f"crop=iw:ih*{keep_h:.3f}:0:0")

    if mirror_horizontal:
        prep_filters.append("hflip")

    prep_filters.append("eq=contrast=1.05:saturation=1.08:brightness=0.01,tpad=stop_mode=clone:stop_duration=8")

    if aspect == "9:16":
        fc_parts.append(
            f"[0:v]{','.join(prep_filters)},split=2[bg_src][fg_src];"
            f"[bg_src]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=28:5,eq=brightness=-0.12[bg];"
            f"[fg_src]scale={tw}:{th}:force_original_aspect_ratio=decrease[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2[framed]"
        )
    else:
        fc_parts.append(
            f"[0:v]{','.join(prep_filters)},scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th}[framed]"
        )

    cur_label = "[framed]"
    if hardsub_clean_mode == "blur_bottom":
        bh = int(th * blur_height_ratio)
        by = th - bh
        fc_parts.append(
            f"{cur_label}split=2[base][strip];"
            f"[strip]crop={tw}:{bh}:0:{by},boxblur=22:4,eq=brightness=-0.10[blurred];"
            f"[base][blurred]overlay=0:{by}[cleaned]"
        )
        cur_label = "[cleaned]"

    post_filters: List[str] = []
    wm_filter = _build_channel_watermark_filter(
        channel_watermark=channel_watermark,
        workspace_root=workspace_root,
        font_name=watermark_font,
        position=watermark_position,
        fontsize=30 if aspect == "9:16" else 28,
        opacity=watermark_opacity,
        accent_hex="0xFFFFFF",
    )
    if wm_filter:
        post_filters.append(wm_filter)
    if burn_subtitles and ass_path.exists():
        ass_esc = _escape_ffmpeg_path(ass_path)
        fdir_esc = _escape_ffmpeg_path(fonts_dir)
        post_filters.append(f"subtitles='{ass_esc}':fontsdir='{fdir_esc}'")

    if post_filters:
        fc_parts.append(f"{cur_label}{','.join(post_filters)}[vout]")
        vmap = "[vout]"
    else:
        vmap = cur_label

    audio_dur = probe_duration(mixed_audio_wav, strict=True)
    with staged_output(out_mp4, kind="mp4", expect_video=True, expect_audio=True) as staged_mp4:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source_video),
            "-i", str(mixed_audio_wav),
            "-filter_complex", ";".join(fc_parts),
            "-map", vmap, "-map", "1:a",
            "-t", f"{audio_dur:.3f}",
            *enc_args,
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(staged_mp4),
        ]
        run_ffmpeg(cmd, "RemakeModeARender")

    print(f"[VIDEO] ✓ Đã xuất video Remake Chế độ A ({aspect}) -> {out_mp4}")
    return out_mp4


# ==============================================================================
# 4. LUỒNG 3: DỰNG VIDEO AUDIO TRUYỆN DÀI SIÊU NHANH (1–3 TIẾNG)
# ==============================================================================

def render_audiobook_video(
    cover_image: Path,
    audio_wav: Path,
    out_mp4: Path,
    workspace_root: Path,
    book_title: str,
    subtitle_line: str = "Truyện Audio Nghe Đêm",
    template: str = "A_wave",
    width: int = 1280,
    height: int = 720,
    fps: int = 24,
    prefer_nvenc: bool = True,
    channel_watermark: str = "",
    watermark_font: str = "Lora-Bold.ttf",
    watermark_position: str = "top_right",
    watermark_opacity: float = 0.72,
) -> Path:
    """Dựng video Audiobook 16:9 với staging & probe bảo toàn master cũ."""
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    dur = probe_duration(audio_wav, strict=True)
    enc_args = get_video_encoder_args(prefer_nvenc=prefer_nvenc, crf=22)
    font_bold = find_font(workspace_root, bold=True)
    font_reg = find_font(workspace_root, bold=False) or font_bold

    safe_title = book_title.replace(":", " -").replace("'", "")[:60]
    safe_sub = subtitle_line.replace(":", " -").replace("'", "")[:70]

    draw_texts = []
    if font_bold:
        fb = _escape_ffmpeg_path(font_bold)
        fr = _escape_ffmpeg_path(font_reg)
        draw_texts.append(
            f"drawtext=fontfile='{fb}':text='{safe_title}':fontcolor=white:fontsize=46:"
            f"x=(w-tw)/2:y=h-215:shadowcolor=black@0.85:shadowx=3:shadowy=3"
        )
        draw_texts.append(
            f"drawtext=fontfile='{fr}':text='{safe_sub}':fontcolor=0xFFD766:fontsize=28:"
            f"x=(w-tw)/2:y=h-152:shadowcolor=black@0.8:shadowx=2:shadowy=2"
        )
    wm_filter = _build_channel_watermark_filter(
        channel_watermark=channel_watermark,
        workspace_root=workspace_root,
        font_name=watermark_font,
        position=watermark_position,
        fontsize=26,
        opacity=watermark_opacity,
        accent_hex="0xFFE8B0",
    )
    if wm_filter:
        draw_texts.append(wm_filter)

    bg_chain = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
        f"vignette=PI/4,drawbox=x=0:y={height-245}:w={width}:h=245:color=black@0.52:t=fill"
    )
    if draw_texts:
        bg_chain += "," + ",".join(draw_texts)

    with staged_output(out_mp4, kind="mp4", expect_video=True, expect_audio=True) as staged_mp4:
        if template == "A_still":
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-framerate", "1", "-i", str(cover_image),
                "-i", str(audio_wav),
                "-vf", bg_chain,
                "-t", f"{dur:.3f}",
                *enc_args, "-r", "1",
                "-c:a", "aac", "-b:a", "160k",
                "-shortest", "-movflags", "+faststart",
                str(staged_mp4),
            ]
        else:
            fc = (
                f"[0:v]{bg_chain}[bg];"
                f"[1:a]showwaves=s={width - 180}x82:mode=cline:rate={fps}:colors=0xFFE082@0.85[wave];"
                f"[bg][wave]overlay=90:{height - 102}:shortest=1[vout]"
            )
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-loop", "1", "-framerate", str(fps), "-i", str(cover_image),
                "-i", str(audio_wav),
                "-filter_complex", fc,
                "-map", "[vout]", "-map", "1:a",
                "-t", f"{dur:.3f}",
                *enc_args,
                "-c:a", "aac", "-b:a", "160k",
                "-movflags", "+faststart",
                str(staged_mp4),
            ]
        run_ffmpeg(cmd, "AudiobookRender")

    print(f"[VIDEO] ✓ Đã xuất video Audiobook ({dur/60:.1f} phút) -> {out_mp4}")
    return out_mp4
