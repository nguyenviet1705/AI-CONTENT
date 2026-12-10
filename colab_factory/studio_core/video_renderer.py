"""Động cơ dựng video tự động bằng FFmpeg GPU NVENC cho cả 3 luồng (Horror / Remake A / Audiobook)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import shutil
import tempfile
import textwrap
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .colab_env import (
    FFmpegExecutionError,
    attempt_temp_dir,
    find_font,
    get_video_encoder_args,
    probe_duration,
    probe_media,
    run_ffmpeg,
    run_ffmpeg_with_progress,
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


def _chunk_sub_segment_for_shorts(seg: Dict[str, Any], max_words: int = 6) -> List[Dict[str, Any]]:
    """Ngắt câu phụ đề dài thành các cụm ngắn 4-6 từ nổi bật chuẩn TikTok/Shorts/Reels khớp tỷ lệ thời gian."""
    txt = str(seg.get("text", "")).replace("\n", " ").replace("{", "(").replace("}", ")").strip()
    if not txt:
        return []
    words = txt.split()
    st = float(seg["start"])
    en = float(seg["end"])
    if len(words) <= max_words or en <= st + 0.15:
        return [{"start": st, "end": en, "text": txt}]

    # Chia đều số từ để không còn 1 từ lẻ trơ trọi ở cụm cuối
    num_chunks = (len(words) + max_words - 1) // max_words
    base_n, rem = divmod(len(words), num_chunks)
    groups: List[str] = []
    idx = 0
    for g in range(num_chunks):
        take = base_n + (1 if g < rem else 0)
        groups.append(" ".join(words[idx : idx + take]))
        idx += take

    total_chars = sum(max(1, len(g)) for g in groups)
    dur = en - st
    cur = st
    out: List[Dict[str, Any]] = []
    for gi, g in enumerate(groups):
        part_dur = dur * (max(1, len(g)) / total_chars)
        g_end = en if gi == len(groups) - 1 else min(en, cur + part_dur)
        out.append({"start": cur, "end": g_end, "text": g})
        cur = g_end
    return out


def build_ass_subtitles(
    segments: List[Dict[str, Any]],
    out_ass: Path,
    play_res_x: int = 1080,
    play_res_y: int = 1920,
    font_name: str = "Be Vietnam Pro",
    font_size: int = 58,
    margin_v: int = 240,
    box_bg: bool = True,
    subtitle_style: str = "box_classic",  # 'shorts_bold' | 'box_classic'
) -> Path:
    """Tạo file phụ đề .ass đẹp, hỗ trợ dấu tiếng Việt sắc nét cho cả 9:16 và 16:9."""
    out_ass = Path(out_ass)
    out_ass.parent.mkdir(parents=True, exist_ok=True)
    style_code = str(subtitle_style or ("box_classic" if box_bg else "shorts_bold")).strip().lower()

    if style_code == "shorts_bold":
        # Chữ vàng sáng đậm viền đen dày không hộp, chia cụm ngắn 5-6 từ kiểu Shorts/TikTok/Reels
        primary_col = "&H0026E0FF"  # Vàng hổ phách nổi bật trên mọi nền (BGR hex)
        border_style = 1
        back_color = "&H96000000"
        outline = 5.0
        shadow = 2.5
        eff_font_size = int(round(font_size * 1.12))
        render_segs: List[Dict[str, Any]] = []
        for seg in segments:
            render_segs.extend(_chunk_sub_segment_for_shorts(seg, max_words=6))
    else:
        primary_col = "&H00FFFFFF"
        border_style = 4 if box_bg else 1
        back_color = "&H90000000" if box_bg else "&H80000000"
        outline = 2.0 if box_bg else 3.5
        shadow = 2.0
        eff_font_size = font_size
        render_segs = segments

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {play_res_x}
PlayResY: {play_res_y}
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{eff_font_size},{primary_col},&H0000FFFF,&H00000000,{back_color},-1,0,0,0,100,100,0,0,{border_style},{outline},{shadow},2,55,55,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for seg in render_segs:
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
    margin_x: int = 34,
    margin_y: int = 28,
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

def _build_hardsub_blur_stage(
    in_label: str,
    out_label: str,
    blur_height_ratio: float,
    blur_offset_ratio: float = 0.0,
) -> str:
    """Làm mờ dải phụ đề tiếng Trung trực tiếp trên khung hình video gốc (đúng cả khi ghép 16:9 vào khung 9:16)."""
    r = max(0.06, min(0.35, float(blur_height_ratio)))
    off = max(0.0, min(0.40, float(blur_offset_ratio)))
    y_frac = max(0.0, min(1.0 - r, 1.0 - r - off))
    return (
        f"{in_label}split=2[hs_base][hs_strip];"
        f"[hs_strip]crop=iw:max(8\\,trunc(ih*{r:.4f}/2)*2):0:max(0\\,trunc(ih*{y_frac:.4f}/2)*2),"
        f"boxblur=lr='min(20,max(1,min(w,h)/2-1))':lp=2:cr='min(10,max(1,min(cw,ch)/2-1))':cp=2,"
        f"eq=brightness=-0.14[hs_blurred];"
        f"[hs_base][hs_blurred]overlay=0:max(0\\,trunc(H*{y_frac:.4f}/2)*2){out_label}"
    )


def _build_top_hook_filters(
    top_hook_title: str,
    workspace_root: Path,
    aspect: str,
) -> List[str]:
    """Vẽ dòng tiêu đề Hook 1–2 dòng nổi bật phía trên khung dọc 9:16 (tự bỏ qua trên 16:9 để tránh đè lên khung phim)."""
    if aspect != "9:16":
        return []
    raw = str(top_hook_title or "").strip()
    if not raw or raw.lower() == "none":
        return []
    font_path = find_font(workspace_root, bold=True)
    if not font_path:
        return []
    fp = _escape_ffmpeg_path(font_path)
    lines = textwrap.wrap(raw.upper(), width=20)[:2]
    fontsize = 56
    line_step = 74
    base_y = 220
    out: List[str] = []
    for i, ln in enumerate(lines):
        safe = _escape_drawtext(ln)
        if not safe:
            continue
        col = "0xFFE026" if i == len(lines) - 1 else "0xFFFFFF"
        out.append(
            f"drawtext=fontfile='{fp}':text='{safe}':"
            f"fontcolor={col}:fontsize={fontsize}:x=(w-text_w)/2:y={base_y + i * line_step}:"
            f"borderw=4:bordercolor=black@0.90:shadowcolor=black@0.85:shadowx=3:shadowy=3:"
            f"box=1:boxcolor=0xA81414@0.82:boxborderw=14"
        )
    return out


def _slice_and_shift_subs(
    sub_segments: List[Dict[str, Any]],
    t_start: float,
    t_end: float,
) -> List[Dict[str, Any]]:
    """Cắt và dịch mốc phụ đề về [0, t_end - t_start] cho từng khúc render song song."""
    dur = max(0.0, t_end - t_start)
    out: List[Dict[str, Any]] = []
    for seg in sub_segments:
        s = float(seg["start"])
        e = float(seg["end"])
        if e <= t_start + 0.01 or s >= t_end - 0.01:
            continue
        ns = max(0.0, s - t_start)
        ne = min(dur, e - t_start)
        if ne > ns + 0.03:
            out.append({"start": ns, "end": ne, "text": seg.get("text", "")})
    return out


def _build_top_delogo_filters(
    frame_w: int,
    frame_h: int,
    *,
    mirror_horizontal: bool = False,
    clean_bilibili_logo: bool = False,
    clean_top_disclaimer: bool = False,
) -> List[str]:
    """Tạo bộ lọc FFmpeg delogo nội suy nền xóa sạch logo Bilibili và dòng chữ cảnh báo mép trên.

    Tọa độ chuẩn đo thực nghiệm trên khung hình Bilibili 16:9 gốc (chỉ xóa đúng vùng có chữ/logo,
    không làm mờ vùng trống ở giữa, tự đổi bên trái/phải theo trạng thái lật gương `mirror_horizontal`).
    """
    if frame_w < 48 or frame_h < 48:
        return []
    filters: List[str] = []

    def _safe_delogo(x_frac: float, y_frac: float, w_frac: float, h_frac: float) -> Optional[str]:
        x = max(1, min(frame_w - 4, int(round(frame_w * x_frac))))
        y = max(1, min(frame_h - 4, int(round(frame_h * y_frac))))
        w = max(2, min(frame_w - x - 1, int(round(frame_w * w_frac))))
        h = max(2, min(frame_h - y - 1, int(round(frame_h * h_frac))))
        if w < 2 or h < 2:
            return None
        return f"delogo=x={x}:y={y}:w={w}:h={h}:show=0"

    if clean_bilibili_logo:
        # Khi lật gương: logo Bilibili + ID nằm góc trên-phải (x=81.8%..99.0%, y=1.4%..10.4%)
        # Khi không lật: nằm góc trên-trái đối xứng (x=1.0%..18.2%)
        bx = 0.818 if mirror_horizontal else 0.010
        f = _safe_delogo(bx, 0.014, 0.172, 0.090)
        if f:
            filters.append(f)

    if clean_top_disclaimer:
        # Khi lật gương: dòng cảnh báo tiếng Trung dài trải từ trên-trái (x=0.5%..66.0%, y=1.0%..6.6%)
        # Chừa nguyên phần trống 66%..81.8% phía trên không bị che thừa!
        dx = 0.005 if mirror_horizontal else 0.340
        f = _safe_delogo(dx, 0.010, 0.655, 0.056)
        if f:
            filters.append(f)

    return filters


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
    blur_offset_ratio: float = 0.0,
    subtitle_style: str = "shorts_bold",
    top_hook_title: str = "",
    parallel_workers: int = 2,
    parallel_min_dur_sec: float = 480.0,
    clean_bilibili_logo: bool = False,
    clean_top_disclaimer: bool = False,
) -> Path:
    """Biến đổi video nguồn (Chế độ A) với staging & probe bảo toàn master cũ.

    Tự động tối ưu:
    - Bỏ bước scale+crop thừa trên CPU khi video 16:9 nguồn đã đúng 1920x1080.
    - Render song song 2 luồng GPU NVENC cho video dài (>=8 phút) tận dụng đủ 2 vCPU + đa luồng NVENC Tesla T4,
      rồi ghép nối không nén lại (-c:v copy) giữ nguyên 100% chất lượng.
    """
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    enc_args = get_video_encoder_args(prefer_nvenc=prefer_nvenc, crf=20)
    font_path = find_font(workspace_root, bold=True)
    fonts_dir = font_path.parent if font_path else Path("/usr/share/fonts")

    if aspect == "9:16":
        tw, th = 1080, 1920
        sub_size, margin_v = 56, 300
    else:
        tw, th = 1920, 1080
        sub_size, margin_v = 52, 75

    ass_path = out_mp4.with_suffix(".ass")
    if burn_subtitles and sub_segments:
        build_ass_subtitles(
            sub_segments, ass_path,
            play_res_x=tw, play_res_y=th,
            font_size=sub_size, margin_v=margin_v,
            box_bg=(subtitle_style != "shorts_bold"),
            subtitle_style=subtitle_style,
        )

    src_info = probe_media(source_video, strict=False)
    v_streams = [st for st in (src_info.get("streams") or []) if st.get("codec_type") == "video"]
    src_w = int(v_streams[0].get("width") or 0) if v_streams else 0
    src_h = int(v_streams[0].get("height") or 0) if v_streams else 0
    src_codec = str(v_streams[0].get("codec_name", "")).lower() if v_streams else ""
    src_dur = float(src_info.get("duration") or 0.0)
    skip_16x9_scale = (aspect == "16:9" and src_w == tw and src_h == th and hardsub_clean_mode != "crop_zoom")

    wm_filter = _build_channel_watermark_filter(
        channel_watermark=channel_watermark,
        workspace_root=workspace_root,
        font_name=watermark_font,
        position=watermark_position,
        fontsize=30 if aspect == "9:16" else 28,
        opacity=watermark_opacity,
        accent_hex="0xFFFFFF",
        margin_x=34,
        margin_y=64 if aspect == "9:16" else 28,
    )
    hook_filters = _build_top_hook_filters(top_hook_title, workspace_root, aspect)

    delogo_filters = _build_top_delogo_filters(
        src_w,
        src_h,
        mirror_horizontal=bool(mirror_horizontal),
        clean_bilibili_logo=bool(clean_bilibili_logo),
        clean_top_disclaimer=bool(clean_top_disclaimer),
    )

    def _build_filtergraph(chunk_ass_path: Optional[Path], add_tpad: bool) -> Tuple[str, str]:
        fc_parts: List[str] = []
        prep_filters: List[str] = []

        if mirror_horizontal:
            prep_filters.append("hflip")
        # Xóa logo Bilibili + dòng cảnh báo trên khung hình gốc (sau lật gương, trước crop_zoom và trước vẽ tên kênh)
        prep_filters.extend(delogo_filters)
        if hardsub_clean_mode == "crop_zoom":
            keep_h = max(0.70, 1.0 - float(blur_height_ratio))
            prep_filters.append(f"crop=iw:ih*{keep_h:.3f}:0:0")

        prep_filters.append("eq=contrast=1.05:saturation=1.08:brightness=0.01")
        if add_tpad:
            prep_filters.append("tpad=stop_mode=clone:stop_duration=8")

        if aspect == "9:16":
            fc_parts.append(
                f"[0:v]{','.join(prep_filters)},split=2[bg_src][fg_src];"
                f"[bg_src]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=28:5,eq=brightness=-0.12[bg];"
                f"[fg_src]scale={tw}:{th}:force_original_aspect_ratio=decrease[fg_scaled]"
            )
            fg_label = "[fg_scaled]"
            if hardsub_clean_mode == "blur_bottom":
                fc_parts.append(_build_hardsub_blur_stage(fg_label, "[fg_clean]", blur_height_ratio, blur_offset_ratio))
                fg_label = "[fg_clean]"
            fc_parts.append(f"[bg]{fg_label}overlay=(W-w)/2:(H-h)/2[framed]")
            cur_label = "[framed]"
        else:
            if skip_16x9_scale:
                fc_parts.append(f"[0:v]{','.join(prep_filters)}[framed]")
            else:
                fc_parts.append(
                    f"[0:v]{','.join(prep_filters)},scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th}[framed]"
                )
            cur_label = "[framed]"
            if hardsub_clean_mode == "blur_bottom":
                fc_parts.append(_build_hardsub_blur_stage(cur_label, "[cleaned]", blur_height_ratio, blur_offset_ratio))
                cur_label = "[cleaned]"

        post_filters: List[str] = list(hook_filters)
        if wm_filter:
            post_filters.append(wm_filter)
        if burn_subtitles and chunk_ass_path is not None and chunk_ass_path.exists():
            ass_esc = _escape_ffmpeg_path(chunk_ass_path)
            fdir_esc = _escape_ffmpeg_path(fonts_dir)
            post_filters.append(f"subtitles='{ass_esc}':fontsdir='{fdir_esc}'")

        if post_filters:
            fc_parts.append(f"{cur_label}{','.join(post_filters)}[vout]")
            return ";".join(fc_parts), "[vout]"
        return ";".join(fc_parts), cur_label

    audio_dur = probe_duration(mixed_audio_wav, strict=True)
    is_nvenc = "h264_nvenc" in enc_args
    enc_label = "GPU h264_nvenc" if is_nvenc else "CPU libx264"
    hw_decode_args: List[str] = ["-hwaccel", "cuda"] if (is_nvenc and src_codec in {"h264", "hevc"}) else []

    can_parallel = (
        int(parallel_workers) >= 2
        and audio_dur >= float(parallel_min_dur_sec)
        and (src_dur <= 0.0 or src_dur >= 2.2)
    )
    mid_t = round(min(audio_dur / 2.0, (src_dur - 1.0) if src_dur > 2.2 else audio_dur / 2.0), 3)
    if mid_t < 0.8 or (audio_dur - mid_t) < 0.8:
        can_parallel = False

    mode_lbl = "Song song 2 luồng" if can_parallel else "1 luồng"
    skip_lbl = " | bỏ scale thừa 1080p" if skip_16x9_scale else ""
    print(
        f"[VIDEO] 🎬 Bắt đầu render Remake ({aspect}, {audio_dur / 60:.1f} phút | {mode_lbl}{skip_lbl}) | "
        f"Encoder: {enc_label}{' + CUDA decode' if hw_decode_args else ''}...",
        flush=True,
    )

    # Render trên ổ SSD cục bộ (/tmp) để -movflags +faststart chạy trong 1-2 giây rồi chép 1 lần lên Drive
    with attempt_temp_dir(Path(tempfile.gettempdir()), prefix="remake_render") as local_tmp:
        local_mp4 = local_tmp / "remake_out.mp4"

        if can_parallel:
            chunks_spec = [
                (0, 0.0, mid_t, False),
                (1, mid_t, audio_dur, True),
            ]

            def _render_video_chunk(spec: Tuple[int, float, float, bool]) -> Path:
                ci, t0, t1, add_tpad = spec
                ch_dur = max(0.2, t1 - t0)
                ch_ass: Optional[Path] = None
                if burn_subtitles and sub_segments:
                    ch_subs = _slice_and_shift_subs(sub_segments, t0, t1)
                    if ch_subs:
                        ch_ass = local_tmp / f"sub_chunk_{ci}.ass"
                        build_ass_subtitles(
                            ch_subs, ch_ass,
                            play_res_x=tw, play_res_y=th,
                            font_size=sub_size, margin_v=margin_v,
                            box_bg=(subtitle_style != "shorts_bold"),
                            subtitle_style=subtitle_style,
                        )
                fc_str, vmap = _build_filtergraph(ch_ass, add_tpad=add_tpad)
                ch_mp4 = local_tmp / f"vchunk_{ci}.mp4"

                def _chunk_cmd(dec_prefix: List[str]) -> List[str]:
                    ss_args = ["-ss", f"{t0:.3f}"] if t0 > 0.001 else []
                    return [
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        *dec_prefix,
                        *ss_args,
                        "-i", str(source_video),
                        "-filter_complex", fc_str,
                        "-map", vmap,
                        "-t", f"{ch_dur:.3f}",
                        *enc_args,
                        "-an",
                        str(ch_mp4),
                    ]

                try:
                    run_ffmpeg_with_progress(
                        _chunk_cmd(hw_decode_args),
                        total_dur_sec=ch_dur,
                        desc=f"RemakePart{ci + 1}/2",
                    )
                except FFmpegExecutionError:
                    if not hw_decode_args:
                        raise
                    run_ffmpeg_with_progress(
                        _chunk_cmd([]),
                        total_dur_sec=ch_dur,
                        desc=f"RemakePart{ci + 1}/2",
                    )
                return ch_mp4

            with ThreadPoolExecutor(max_workers=2) as pool:
                vchunk_paths = list(pool.map(_render_video_chunk, chunks_spec))

            concat_txt = local_tmp / "vchunks.txt"
            concat_txt.write_text("\n".join(_concat_entry(p) for p in vchunk_paths), encoding="utf-8")
            run_ffmpeg([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-i", str(mixed_audio_wav),
                "-map", "0:v", "-map", "1:a",
                "-t", f"{audio_dur:.3f}",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart",
                str(local_mp4),
            ], "RemakeParallelConcatMux")
        else:
            fc_str, vmap = _build_filtergraph(ass_path if (burn_subtitles and ass_path.exists()) else None, add_tpad=True)

            def _build_remake_cmd(target_mp4: Path, decode_prefix: List[str]) -> List[str]:
                return [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    *decode_prefix,
                    "-i", str(source_video),
                    "-i", str(mixed_audio_wav),
                    "-filter_complex", fc_str,
                    "-map", vmap, "-map", "1:a",
                    "-t", f"{audio_dur:.3f}",
                    *enc_args,
                    "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart",
                    str(target_mp4),
                ]

            try:
                run_ffmpeg_with_progress(
                    _build_remake_cmd(local_mp4, hw_decode_args),
                    total_dur_sec=audio_dur,
                    desc="RemakeModeARender",
                )
            except FFmpegExecutionError:
                if not hw_decode_args:
                    raise
                print("[VIDEO] ⚠️ GPU decode gặp định dạng lạ -> tự chuyển sang giải mã CPU + nén GPU NVENC...", flush=True)
                run_ffmpeg_with_progress(
                    _build_remake_cmd(local_mp4, []),
                    total_dur_sec=audio_dur,
                    desc="RemakeModeARender",
                )

        with staged_output(out_mp4, kind="mp4", expect_video=True, expect_audio=True) as staged_mp4:
            shutil.copy2(local_mp4, staged_mp4)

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

    enc_label = "GPU h264_nvenc" if "h264_nvenc" in enc_args else "CPU libx264"
    print(f"[VIDEO] 🎬 Bắt đầu render Audiobook ({dur / 60:.1f} phút, {template}) | Encoder: {enc_label}...", flush=True)

    with attempt_temp_dir(Path(tempfile.gettempdir()), prefix="audiobook_render") as local_tmp:
        local_mp4 = local_tmp / "audiobook_out.mp4"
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
                str(local_mp4),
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
                str(local_mp4),
            ]
        run_ffmpeg_with_progress(cmd, total_dur_sec=dur, desc="AudiobookRender")
        with staged_output(out_mp4, kind="mp4", expect_video=True, expect_audio=True) as staged_mp4:
            shutil.copy2(local_mp4, staged_mp4)

    print(f"[VIDEO] ✓ Đã xuất video Audiobook ({dur/60:.1f} phút) -> {out_mp4}")
    return out_mp4
