"""Parser kịch bản kinh dị có thẻ đạo diễn + Parser truyện dài (.txt/.docx/.epub/.pdf) + Tiện ích SRT."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ==============================================================================
# 1. PARSER KỊCH BẢN KINH DỊ CÓ THẺ ĐẠO DIỄN (LUỒNG 2)
# ==============================================================================

SCENE_RE = re.compile(r"^\[SCENE:\s*([A-Za-z0-9_-]+)(?:\s*\|\s*(.+?))?\]$", re.IGNORECASE)
PAUSE_RE = re.compile(r"^\[(?:NGHỈ|NGHI|PAUSE)\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*s?\]$", re.IGNORECASE)
MUTE_RE = re.compile(r"^\[(?:NHẠC\s*TẮT|NHAC\s*TAT|MUSIC\s*MUTE)\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*s?\]$", re.IGNORECASE)
SFX_RE = re.compile(r"^\[SFX\s*:\s*([A-Za-z0-9_.\-\s]+?)(?:\s*\|\s*(.+?))?\]$", re.IGNORECASE)
VOICE_RE = re.compile(r"^\[VOICE\s*:\s*([A-Za-z0-9_\-\s]+)\]$", re.IGNORECASE)
DIRECTIVE_RE = re.compile(
    r"^\[("
    r"THUMB|THUMB_HEADLINE|BADGE|THUMB_BADGE|"
    r"TITLE|BOOK_TITLE|EPISODE|EPISODE_LABEL|TOPIC|TOPIC_HINT|"
    r"DESCRIPTION|TAGS|"
    r"CHANNEL|CHANNEL_WATERMARK|WATERMARK_FONT|WATERMARK_POSITION|"
    r"NARRATOR|NARRATOR_VOICE|RADIO|RADIO_VOICE|ALT|ALT_VOICE|"
    r"DIALOGUE|DIALOGUE_VOICE|DUAL_VOICE|DUAL_VOICE_DIALOGUE|"
    r"PITCH|VOICE_PITCH|VOICE_PITCH_SEMITONES|SPEED|VOICE_SPEED|"
    r"AUDIO_STYLE|HORROR_AUDIO_STYLE|MUSIC|MUSIC_FILE|AMBIENCE|AMBIENCE_FILE|"
    r"MUSIC_DB|AMBIENCE_DB|SFX_DB|"
    r"OVERLAY|OVERLAY_MODE|CCTV|CCTV_LABEL|"
    r"IMAGE_MODE|IMAGE_SOURCE_MODE|SEED|IMAGE_SEED|"
    r"TEMPLATE|VIDEO_TEMPLATE|AI_COVER|GENERATE_AI_COVER|COVER_PROMPT|COVER_PROMPT_EN|"
    r"ASPECT|ASPECT_RATIO|HARDSUB|HARDSUB_CLEAN_MODE|BLUR_RATIO|BLUR_HEIGHT_RATIO|BLUR_OFFSET|BLUR_BOTTOM_OFFSET|"
    r"MIRROR|MIRROR_HORIZONTAL|BURN_SUB|BURN_SUBTITLES|SUB_STYLE|SUBTITLE_STYLE|"
    r"CLEAN_BILIBILI|CLEAN_BILIBILI_LOGO|CLEAN_TOP_TEXT|CLEAN_TOP_DISCLAIMER|"
    r"HOOK|TOP_HOOK|TOP_HOOK_TITLE|AUDIO_MIX|AUDIO_MIX_MODE|ORIG_DB|ORIGINAL_BG_DB"
    r")\s*:\s*(.*?)\]$",
    re.IGNORECASE,
)
CAST_DIRECTIVE_RE = re.compile(r"^\[CAST_([A-Za-z0-9_]+)\s*:\s*(.*?)\]$", re.IGNORECASE)
SPEAKER_PREFIX_RE = re.compile(r"^\[([A-Za-z0-9_\s]+)\]\s*[:\-–—]?\s*(.+)$")

_DIRECTIVE_KEY_MAP = {
    "thumb": "thumb_headline",
    "thumb_headline": "thumb_headline",
    "badge": "thumb_badge",
    "thumb_badge": "thumb_badge",
    "title": "book_title",
    "book_title": "book_title",
    "episode": "episode_label",
    "episode_label": "episode_label",
    "topic": "topic_hint",
    "topic_hint": "topic_hint",
    "description": "description",
    "tags": "tags",
    "channel": "channel_watermark",
    "channel_watermark": "channel_watermark",
    "watermark_font": "watermark_font",
    "watermark_position": "watermark_position",
    "narrator": "narrator_voice",
    "narrator_voice": "narrator_voice",
    "radio": "radio_voice",
    "radio_voice": "radio_voice",
    "alt": "alt_voice",
    "alt_voice": "alt_voice",
    "dialogue": "dialogue_voice",
    "dialogue_voice": "dialogue_voice",
    "dual_voice": "dual_voice_dialogue",
    "dual_voice_dialogue": "dual_voice_dialogue",
    "pitch": "voice_pitch_semitones",
    "voice_pitch": "voice_pitch_semitones",
    "voice_pitch_semitones": "voice_pitch_semitones",
    "speed": "voice_speed",
    "voice_speed": "voice_speed",
    "audio_style": "horror_audio_style",
    "horror_audio_style": "horror_audio_style",
    "music": "music_file",
    "music_file": "music_file",
    "ambience": "ambience_file",
    "ambience_file": "ambience_file",
    "music_db": "music_db",
    "ambience_db": "ambience_db",
    "sfx_db": "sfx_db",
    "overlay": "overlay_mode",
    "overlay_mode": "overlay_mode",
    "cctv": "cctv_label",
    "cctv_label": "cctv_label",
    "image_mode": "image_source_mode",
    "image_source_mode": "image_source_mode",
    "seed": "image_seed",
    "image_seed": "image_seed",
    "template": "video_template",
    "video_template": "video_template",
    "ai_cover": "generate_ai_cover",
    "generate_ai_cover": "generate_ai_cover",
    "cover_prompt": "cover_prompt_en",
    "cover_prompt_en": "cover_prompt_en",
    "aspect": "aspect_ratio",
    "aspect_ratio": "aspect_ratio",
    "hardsub": "hardsub_clean_mode",
    "hardsub_clean_mode": "hardsub_clean_mode",
    "blur_ratio": "blur_height_ratio",
    "blur_height_ratio": "blur_height_ratio",
    "blur_offset": "blur_bottom_offset",
    "blur_bottom_offset": "blur_bottom_offset",
    "mirror": "mirror_horizontal",
    "mirror_horizontal": "mirror_horizontal",
    "clean_bilibili": "clean_bilibili_logo",
    "clean_bilibili_logo": "clean_bilibili_logo",
    "clean_top_text": "clean_top_disclaimer",
    "clean_top_disclaimer": "clean_top_disclaimer",
    "burn_sub": "burn_subtitles",
    "burn_subtitles": "burn_subtitles",
    "sub_style": "subtitle_style",
    "subtitle_style": "subtitle_style",
    "hook": "top_hook_title",
    "top_hook": "top_hook_title",
    "top_hook_title": "top_hook_title",
    "audio_mix": "audio_mix_mode",
    "audio_mix_mode": "audio_mix_mode",
    "orig_db": "original_bg_db",
    "original_bg_db": "original_bg_db",
}


def extract_script_directives(script_text: str) -> Dict[str, str]:
    """Đọc toàn bộ các thẻ cấu hình đầu file ([THUMB:...], [NARRATOR:...], [CAST_NAM1:...], [TITLE:...], ...)."""
    out: Dict[str, str] = {}
    for raw_line in script_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        m = DIRECTIVE_RE.match(line)
        if m:
            norm_k = _DIRECTIVE_KEY_MAP.get(m.group(1).strip().lower())
            val = m.group(2).strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1].strip()
            if norm_k:
                out[norm_k] = val
            continue
        cm = CAST_DIRECTIVE_RE.match(line)
        if cm:
            role_k = f"cast_{cm.group(1).strip().lower()}"
            val = cm.group(2).strip()
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1].strip()
            if val:
                out[role_k] = val
    return out


def extract_speaker_and_text(raw_text: str, default_role: str = "narrator") -> Tuple[str, str]:
    """Tách thẻ vai nhân vật đầu câu thoại Remake (chấp nhận cả [NAM1]: / [NAM 1] - và tước Markdown thừa)."""
    s = str(raw_text or "").strip()
    role = str(default_role or "narrator").strip().lower()
    m = SPEAKER_PREFIX_RE.match(s)
    if m:
        candidate_role = re.sub(r"\s+", "", m.group(1).strip()).lower()
        # Chỉ nhận dạng thẻ vai hợp lý (ngắn, ASCII, không chứa dấu cách thừa sau chuẩn hóa)
        if candidate_role and len(candidate_role) <= 18:
            role = candidate_role
            s = m.group(2).strip()
    # Loại bỏ ký tự Markdown thừa nếu ChatGPT có lỡ sinh ra
    s = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", s)
    return role, re.sub(r"\s+", " ", s).strip()


_CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
_STAGE_NOTE_RE = re.compile(r"\(([^()\n]{2,36})\)")


def lint_remake_srt(
    segments_vi: List[Dict[str, Any]],
    cast_map: Dict[str, str],
    segments_zh: Optional[List[Dict[str, Any]]] = None,
) -> List[str]:
    """Kiểm tra QA nhanh file translated_vi.srt của NB01 trước khi chạy TTS tốn GPU."""
    warnings: List[str] = []
    if not segments_vi:
        warnings.append("File translated_vi.srt không có câu thoại hợp lệ nào!")
        return warnings

    # 1. Cảnh báo nếu số câu dịch bị hụt hoặc bỏ sót cụ thể mốc thời gian nào so với bản Trung gốc
    if segments_zh:
        if len(segments_zh) >= 10:
            ratio = len(segments_vi) / float(len(segments_zh))
            if ratio < 0.80:
                warnings.append(
                    f"Số câu dịch ({len(segments_vi)}) ít hơn rõ rệt so với bản gốc ({len(segments_zh)} câu, chỉ đạt {int(ratio*100)}%) "
                    f"— kiểm tra xem ChatGPT có bị cắt cụt nửa sau không!"
                )
        missing_spots: List[str] = []
        for z_idx, zseg in enumerate(segments_zh, 1):
            zs = float(zseg.get("start", 0.0))
            ze = float(zseg.get("end", zs + 0.5))
            z_txt = str(zseg.get("text", "")).strip()
            # Bỏ qua các tiếng cảm thán/hét 1-2 ký tự có thể cố tình giữ âm gốc
            if len(z_txt) <= 2:
                continue
            has_overlap = any(
                float(vseg.get("end", 0.0)) >= zs - 1.2 and float(vseg.get("start", 0.0)) <= ze + 1.2
                for vseg in segments_vi
            )
            if not has_overlap:
                missing_spots.append(f"#{zseg.get('id', z_idx)} ({fmt_yt_time(zs)})")
        if missing_spots:
            sample = ", ".join(missing_spots[:8])
            extra = f" ... (+{len(missing_spots) - 8} mốc nữa)" if len(missing_spots) > 8 else ""
            warnings.append(
                f"Phát hiện {len(missing_spots)} câu gốc có thể bị ChatGPT bỏ sót khi dịch: {sample}{extra}"
            )

    cjk_hits: List[str] = []
    bracket_hits: List[str] = []
    note_hits: List[str] = []
    unknown_roles: set[str] = set()

    for idx, seg in enumerate(segments_vi, 1):
        raw_t = str(seg.get("text", "")).strip()
        role, clean_t = extract_speaker_and_text(raw_t)
        if role not in cast_map:
            unknown_roles.add(role)
        if _CJK_CHAR_RE.search(clean_t):
            cjk_hits.append(f"#{idx}: {clean_t[:60]}")
        if "[" in clean_t or "]" in clean_t:
            bracket_hits.append(f"#{idx}: {clean_t[:60]}")
        nm = _STAGE_NOTE_RE.search(clean_t)
        if nm:
            note_hits.append(f"#{idx}: ({nm.group(1)})")

    if unknown_roles:
        warnings.append(
            f"Phát hiện mã vai chưa khai báo ({', '.join(sorted(unknown_roles))}) -> sẽ tự chuyển về giọng chính '{cast_map.get('narrator', '')}'."
        )
    if cjk_hits:
        warnings.append(f"Còn sót chữ tiếng Trung chưa dịch ở {len(cjk_hits)} câu (vd: {'; '.join(cjk_hits[:3])}).")
    if bracket_hits:
        warnings.append(f"Phát hiện dấu ngoặc vuông [...] thừa trong lời thoại ở {len(bracket_hits)} câu (vd: {'; '.join(bracket_hits[:3])}).")
    if note_hits:
        warnings.append(
            f"Phát hiện chú thích trong ngoặc (...) có thể bị TTS đọc thành tiếng ở {len(note_hits)} câu (vd: {'; '.join(note_hits[:3])})."
        )
    return warnings


def _parse_bool_directive(val: str, default: bool) -> bool:
    s = str(val or "").strip().lower()
    if s in {"1", "true", "yes", "on", "bat", "bật", "co", "có"}:
        return True
    if s in {"0", "false", "no", "off", "tat", "tắt", "khong", "không", "none"}:
        return False
    return default


def _parse_float_directive(
    val: str,
    default: float,
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
) -> float:
    try:
        v = float(str(val).strip().replace(",", "."))
    except Exception:
        return default
    if min_val is not None:
        v = max(min_val, v)
    if max_val is not None:
        v = min(max_val, v)
    return v


def _parse_int_directive(val: str, default: int) -> int:
    try:
        return int(float(str(val).strip()))
    except Exception:
        return default


def resolve_script_option(
    key: str,
    form_value: Any,
    directives: Optional[Dict[str, str]],
    *,
    form_default: Any,
    fallback: Any = None,
    use_script_config: bool = True,
    kind: str = "str",
    min_val: Optional[float] = None,
    max_val: Optional[float] = None,
    allowed: Optional[set[str]] = None,
    extract_paren_code: bool = False,
) -> Any:
    """Ưu tiên: (1) Giá trị bạn sửa khác mặc định trên Form -> (2) Thẻ [KEY: ...] trong file kịch bản -> (3) Mặc định."""
    if fallback is None:
        fallback = form_default

    def _is_unchanged(cur: Any, dft: Any) -> bool:
        if kind == "str":
            c = str(cur or "").strip()
            d = str(dft or "").strip()
            return (c == d) or (c.lower() in {"", "auto"})
        if kind == "float":
            try:
                return abs(float(cur) - float(dft)) < 1e-6
            except Exception:
                return True
        if kind == "int":
            try:
                return int(cur) == int(dft)
            except Exception:
                return True
        if kind == "bool":
            return bool(cur) == bool(dft)
        return cur == dft

    # 1. Nếu người dùng (hoặc test) chủ động sửa giá trị khác mặc định trên Form -> ưu tiên Form!
    if not _is_unchanged(form_value, form_default):
        if kind == "str":
            return str(form_value).strip()
        if kind == "float":
            return float(form_value)
        if kind == "int":
            return int(form_value)
        if kind == "bool":
            return bool(form_value)
        return form_value

    # 2. Nếu ô trên Form vẫn giữ mặc định (hoặc trống / auto) -> tự lấy từ thẻ đầu file kịch bản!
    if use_script_config and directives and key in directives:
        raw = str(directives[key]).strip()
        if kind == "str":
            if raw.lower() == "auto":
                return fallback
            cleaned = raw
            if extract_paren_code or allowed is not None:
                m = re.search(r"\(([^()]+)\)\s*$", raw)
                if m:
                    cleaned = m.group(1).strip()
            if allowed is not None:
                allowed_map = {a.lower(): a for a in allowed}
                if cleaned.lower() in allowed_map:
                    return allowed_map[cleaned.lower()]
                if raw.lower() in allowed_map:
                    return allowed_map[raw.lower()]
                return fallback
            return cleaned
        if kind == "float":
            return _parse_float_directive(raw, float(fallback), min_val=min_val, max_val=max_val)
        if kind == "int":
            return _parse_int_directive(raw, int(fallback))
        if kind == "bool":
            return _parse_bool_directive(raw, bool(fallback))

    # 3. Không có thẻ trong file -> dùng fallback
    return fallback


def resolve_watermark_option(
    form_watermark: str,
    brand_default_name: str,
    explicit_none_on_form: bool,
    directives: Optional[Dict[str, str]],
    *,
    use_script_config: bool = True,
) -> str:
    """Giải quyết tên kênh watermark: Form (kể cả 'none') > [CHANNEL: ...] trong kịch bản > brand mặc định."""
    if explicit_none_on_form:
        return ""
    cur = str(form_watermark or "").strip()
    if cur and cur != brand_default_name:
        return "" if cur.lower() == "none" else cur
    if use_script_config and directives and "channel_watermark" in directives:
        raw = str(directives["channel_watermark"]).strip()
        if raw.lower() == "none":
            return ""
        if raw and raw.lower() != "auto":
            return raw
    return cur or brand_default_name


@dataclass
class ScriptEvent:
    kind: str  # 'scene' | 'pause' | 'music_mute' | 'sfx' | 'speech'
    text: str = ""
    voice: str = "narrator"
    scene_id: str = "01"
    scene_prompt: str = ""
    duration: float = 0.0
    sfx_name: str = ""
    sfx_prompt: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


_DIVIDER_RE = re.compile(r"^[\*_~\-=\s]{3,}$")
_LEADING_MD_RE = re.compile(r"^(?:>+\s*|[-*+]\s+)")
_TAG_TRAILING_NOTE_RE = re.compile(r"^(\[[^\]]+\])\s*\(([^)\n]+)\)\s*$")


def _clean_speech_markdown(text: str) -> str:
    """Loại bỏ ký tự định dạng Markdown thừa (**, *, _, >, gạch đầu dòng) khỏi lời kể TTS."""
    s = _LEADING_MD_RE.sub("", text.strip())
    s = re.sub(r"\*\*([^*\n]+)\*\*", r"\1", s)
    s = re.sub(r"__([^_\n]+)__", r"\1", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", s)
    s = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", s)
    s = re.sub(r"`([^`\n]+)`", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def parse_horror_script(script_text: str) -> Tuple[List[ScriptEvent], List[Dict[str, str]]]:
    """Chuyển kịch bản có thẻ [SCENE]/[NGHỈ]/[NHẠC TẮT]/[SFX]/[VOICE] thành chuỗi sự kiện dựng phim."""
    events: List[ScriptEvent] = []
    scenes: List[Dict[str, str]] = []
    seen_scenes: set[str] = set()

    current_voice = "narrator"
    current_scene = "01"

    for raw_line in script_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("```") or line.startswith("---") or _DIVIDER_RE.match(line):
            continue
        tn = _TAG_TRAILING_NOTE_RE.match(line)
        if tn:
            line = tn.group(1).strip()
        if DIRECTIVE_RE.match(line):
            continue

        m = SCENE_RE.match(line)
        if m:
            sid = m.group(1).strip().zfill(2)
            prompt = (m.group(2) or "").strip()
            current_scene = sid
            events.append(ScriptEvent(kind="scene", scene_id=sid, scene_prompt=prompt))
            if sid not in seen_scenes:
                seen_scenes.add(sid)
                scenes.append({"scene_id": sid, "prompt": prompt})
            continue

        m = VOICE_RE.match(line)
        if m:
            current_voice = m.group(1).strip().lower()
            continue

        m = PAUSE_RE.match(line)
        if m:
            dur = max(0.2, min(6.0, float(m.group(1))))
            events.append(ScriptEvent(kind="pause", duration=dur, scene_id=current_scene))
            continue

        m = MUTE_RE.match(line)
        if m:
            dur = max(0.5, min(8.0, float(m.group(1))))
            events.append(ScriptEvent(kind="music_mute", duration=dur, scene_id=current_scene))
            continue

        m = SFX_RE.match(line)
        if m:
            sfx_name = re.sub(r"\s+", "_", m.group(1).strip().lower())
            sfx_prompt = (m.group(2) or "").strip()
            events.append(ScriptEvent(kind="sfx", sfx_name=sfx_name, sfx_prompt=sfx_prompt, scene_id=current_scene))
            continue

        # Xử lý trường hợp có thẻ inline kiểu [NGHỈ 1s] nằm giữa dòng lời thoại
        inline_parts = re.split(r"(\[(?:NGHỈ|NGHI|PAUSE|SFX|NHẠC\s*TẮT|NHAC\s*TAT)[^\]]*\])", line, flags=re.IGNORECASE)
        for part in inline_parts:
            part = part.strip()
            if not part:
                continue
            pm = PAUSE_RE.match(part)
            if pm:
                events.append(ScriptEvent(kind="pause", duration=float(pm.group(1)), scene_id=current_scene))
                continue
            mm = MUTE_RE.match(part)
            if mm:
                events.append(ScriptEvent(kind="music_mute", duration=float(mm.group(1)), scene_id=current_scene))
                continue
            sm = SFX_RE.match(part)
            if sm:
                sfx_name = re.sub(r"\s+", "_", sm.group(1).strip().lower())
                sfx_prompt = (sm.group(2) or "").strip()
                events.append(ScriptEvent(kind="sfx", sfx_name=sfx_name, sfx_prompt=sfx_prompt, scene_id=current_scene))
                continue
            cleaned_speech = _clean_speech_markdown(part)
            if cleaned_speech:
                events.append(ScriptEvent(kind="speech", text=cleaned_speech, voice=current_voice, scene_id=current_scene))

    if not scenes:
        scenes.append({
            "scene_id": "01",
            "prompt": "First-person POV dim empty Vietnamese apartment hallway at 2am, flickering warm light, moody dark cinematic, no people",
        })
    return events, scenes


def lint_horror_script(script_text: str) -> List[str]:
    """Kiểm tra nhanh lỗi cú pháp hay gặp do AI sinh ra trước khi chạy TTS/SDXL tốn GPU."""
    warnings: List[str] = []
    directives = extract_script_directives(script_text)
    events, scenes = parse_horror_script(script_text)

    # 1. Phát hiện thẻ [...] lạ hoặc sai chính tả/có dấu tiếng Việt/dính ghi chú bị rò vào lời đọc TTS
    for raw_line in script_text.splitlines():
        s_line = raw_line.strip()
        tn = _TAG_TRAILING_NOTE_RE.match(s_line)
        if tn:
            warnings.append(
                f"Phát hiện chú thích thừa sau thẻ (đã tự lọc khỏi TTS, nên xóa gọn): {s_line[:90]}"
            )
    leaked_brackets = [e.text for e in events if e.kind == "speech" and ("[" in e.text or "]" in e.text)]
    for snippet in leaked_brackets[:5]:
        warnings.append(
            f"Phát hiện ngoặc vuông [...] rò vào lời đọc TTS (có thể sai tên thẻ, tên SFX có dấu hoặc dính chú thích sau thẻ): {snippet[:90]}"
        )
    if len(leaked_brackets) > 5:
        warnings.append(f"... và còn {len(leaked_brackets) - 5} dòng chứa [...] khác rò vào lời đọc.")

    # 2. Phát hiện dấu hiệu AI tự cắt cụt/tóm tắt truyện
    trunc_re = re.compile(r"(giữ nguyên đoạn|phần còn lại giữ nguyên|tiếp tục như bản gốc|lược bớt|\.\.\.\s*hết phần)", re.IGNORECASE)
    for e in events:
        if e.kind == "speech" and trunc_re.search(e.text):
            warnings.append(f"Nghi ngờ AI tự rút gọn/chèn ghi chú vào truyện: {e.text[:90]}")
            break

    # 3. Kiểm tra thẻ [VOICE: ...] lạ hoặc quên trả về [VOICE: narrator] quá lâu
    valid_voices = {"narrator", "radio", "alt", "whisper"}
    non_narrator_streak = 0
    non_narrator_role = ""
    flagged_roles: set[str] = set()
    for e in events:
        if e.kind != "speech":
            continue
        v = e.voice.lower()
        if v not in valid_voices and v not in flagged_roles:
            flagged_roles.add(v)
            warnings.append(f"Thẻ [VOICE: {v}] không nằm trong 4 vai chuẩn (narrator/radio/alt/whisper) -> sẽ bị fallback về narrator.")
        if v != "narrator":
            non_narrator_streak += 1
            non_narrator_role = v
        else:
            if non_narrator_streak > 12:
                warnings.append(f"Đoạn [VOICE: {non_narrator_role}] kéo dài {non_narrator_streak} dòng liên tiếp — kiểm tra xem AI có quên trả về [VOICE: narrator] không.")
            non_narrator_streak = 0
    if non_narrator_streak > 12:
        warnings.append(f"Đoạn cuối giữ [VOICE: {non_narrator_role}] suốt {non_narrator_streak} dòng — kiểm tra xem AI có quên trả về [VOICE: narrator] không.")

    # 4. Kiểm tra định dạng tên file [MUSIC:] / [AMBIENCE:]
    audio_exts = (".wav", ".mp3", ".m4a", ".flac", ".ogg")
    m_val = directives.get("music_file", "").strip()
    if m_val and m_val.lower() not in {"auto", "none"} and not m_val.lower().endswith(audio_exts):
        warnings.append(f"[MUSIC: {m_val}] thiếu đuôi file (.wav/.mp3) — có thể không khớp đúng bản nhạc mong muốn.")
    a_val = directives.get("ambience_file", "").strip()
    if a_val and a_val.lower() not in {"auto", "none"} and not a_val.lower().endswith(audio_exts):
        warnings.append(f"[AMBIENCE: {a_val}] thiếu đuôi file (.wav/.mp3) — tiếng môi trường sẽ không tải được.")

    # 5. Kiểm tra độ dài prompt [SCENE:] để tránh vượt 77-token CLIP của SDXL
    for sc in scenes:
        w_cnt = len(sc.get("prompt", "").split())
        if w_cnt > 45:
            warnings.append(f"[SCENE: {sc['scene_id']}] mô tả hơi dài ({w_cnt} từ) — nên gọn 15–30 từ tiếng Anh vì SDXL tự nối phong cách kinh dị sẵn.")

    # 6. Kiểm tra mật độ SFX quá dày
    speech_words = sum(len(e.text.split()) for e in events if e.kind == "speech")
    sfx_cnt = sum(1 for e in events if e.kind == "sfx")
    if sfx_cnt > 60 or (speech_words >= 500 and sfx_cnt > speech_words / 40):
        warnings.append(f"Mật độ SFX khá dày ({sfx_cnt} SFX / {speech_words} từ) — nên giữ khoảng 15–35 SFX để đỡ rối tai.")

    return warnings


# ==============================================================================
# 2. PARSER TRUYỆN DÀI AUDIOBOOK (.txt / .docx / .epub / .pdf) (LUỒNG 3)
# ==============================================================================

JUNK_LINE_PATTERNS = [
    re.compile(r"https?://\S+", re.IGNORECASE),
    re.compile(r"\b(?:truyenfull|webtruyen|metruyenchu|wattpad|sstruyen|tangthuvien)\S*", re.IGNORECASE),
    re.compile(r"^\s*(?:nguồn|source|converter|editor|beta)\s*[:：].*$", re.IGNORECASE),
    re.compile(r"^\s*(?:chúc các bạn đọc truyện vui vẻ|cảm ơn đã theo dõi|nhớ bấm đăng ký).*$", re.IGNORECASE),
]

CHAPTER_HEADING_RE = re.compile(
    r"^\s*(?:chương|chuong|phần|phan|hồi|hoi|tập|tap|chapter)\s+(\d+|[IVXLCDM]+)\b.*$",
    re.IGNORECASE,
)


def read_book_file(file_path: str | Path) -> str:
    """Đọc văn bản từ .txt, .md, .docx, .epub hoặc .pdf."""
    p = Path(file_path)
    ext = p.suffix.lower()
    if ext in {".txt", ".md"}:
        return p.read_text(encoding="utf-8", errors="replace")
    if ext == ".docx":
        import docx  # type: ignore

        doc = docx.Document(str(p))
        return "\n".join(para.text for para in doc.paragraphs)
    if ext == ".pdf":
        import fitz  # type: ignore

        doc = fitz.open(str(p))
        return "\n".join(page.get_text("text") for page in doc)
    if ext == ".epub":
        import ebooklib  # type: ignore
        from ebooklib import epub  # type: ignore
        from bs4 import BeautifulSoup  # type: ignore

        book = epub.read_epub(str(p))
        texts = []
        for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
            soup = BeautifulSoup(item.get_content(), "html.parser")
            texts.append(soup.get_text("\n"))
        return "\n\n".join(texts)
    raise ValueError(f"Định dạng chưa hỗ trợ: {ext}. Hãy dùng .txt, .docx, .epub hoặc .pdf.")


def clean_book_text(raw_text: str) -> str:
    """Loại bỏ watermark, link web truyện và chuẩn hóa khoảng trắng."""
    lines = []
    for line in raw_text.splitlines():
        s = line.strip()
        if not s:
            lines.append("")
            continue
        if DIRECTIVE_RE.match(s):
            continue
        if any(pat.search(s) for pat in JUNK_LINE_PATTERNS):
            continue
        s = re.sub(r"[*_~=#]{3,}", "", s).strip()
        if s:
            lines.append(s)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


@dataclass
class BookChapter:
    index: int
    title: str
    paragraphs: List[str] = field(default_factory=list)


def split_into_chapters(raw_text: str, fallback_words_per_chapter: int = 1800) -> List[BookChapter]:
    """Tự nhận diện tiêu đề Chương/Phần; nếu truyện không chia chương sẽ tự cắt đều để tạo YouTube Chapters."""
    cleaned = clean_book_text(raw_text)
    chapters: List[BookChapter] = []
    cur_title = ""
    cur_paras: List[str] = []

    for line in cleaned.splitlines():
        s = line.strip()
        if not s:
            continue
        if CHAPTER_HEADING_RE.match(s) and len(s) <= 120:
            if cur_paras:
                chapters.append(BookChapter(index=len(chapters) + 1, title=cur_title or f"Phần {len(chapters) + 1}", paragraphs=cur_paras))
                cur_paras = []
            cur_title = s
        else:
            cur_paras.append(s)

    if cur_paras:
        chapters.append(BookChapter(index=len(chapters) + 1, title=cur_title or f"Phần {len(chapters) + 1}", paragraphs=cur_paras))

    # Nếu cả file chỉ ra 1 chương rất dài, tự chia thành các phần hợp lý để tạo Chapters
    if len(chapters) == 1:
        all_paras = chapters[0].paragraphs
        total_words = sum(len(p.split()) for p in all_paras)
        if total_words > fallback_words_per_chapter * 1.6:
            rebuilt: List[BookChapter] = []
            buf: List[str] = []
            w_cnt = 0
            for p in all_paras:
                buf.append(p)
                w_cnt += len(p.split())
                if w_cnt >= fallback_words_per_chapter:
                    idx = len(rebuilt) + 1
                    rebuilt.append(BookChapter(index=idx, title=f"Phần {idx}", paragraphs=buf))
                    buf = []
                    w_cnt = 0
            if buf:
                idx = len(rebuilt) + 1
                rebuilt.append(BookChapter(index=idx, title=f"Phần {idx}", paragraphs=buf))
            return rebuilt

    return chapters


def split_paragraph_dialogues(paragraph: str) -> List[Tuple[str, bool]]:
    """Tách đoạn thành các khúc (text, is_dialogue) nếu bật chế độ đổi giọng hội thoại trong ngoặc kép."""
    normalized = paragraph.replace("\u201c", '"').replace("\u201d", '"')
    parts = re.split(r'("[^"]{4,}")', normalized)
    out: List[Tuple[str, bool]] = []
    for p in parts:
        s = p.strip()
        if not s:
            continue
        if s.startswith('"') and s.endswith('"'):
            inner = s.strip('"').strip()
            if inner:
                out.append((inner, True))
        else:
            out.append((s, False))
    return out


# ==============================================================================
# 3. TIỆN ÍCH PHỤ ĐỀ SRT & YOUTUBE CHAPTERS
# ==============================================================================

def fmt_srt_time(seconds: float) -> str:
    ms = max(0, int(round(seconds * 1000)))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fmt_yt_time(seconds: float) -> str:
    sec = max(0, int(round(seconds)))
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    return f"{h:d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"


def write_srt(segments: List[Dict[str, Any]], out_path: str | Path) -> Path:
    """Ghi danh sách [{'start': float, 'end': float, 'text': str}] thành file .srt chuẩn."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    blocks = []
    for idx, seg in enumerate(segments, 1):
        txt = str(seg.get("text", "")).strip()
        if not txt:
            continue
        blocks.append(f"{idx}\n{fmt_srt_time(float(seg['start']))} --> {fmt_srt_time(float(seg['end']))}\n{txt}\n")
    out.write_text("\n".join(blocks), encoding="utf-8")
    return out


def parse_srt(srt_text: str) -> List[Dict[str, Any]]:
    """Đọc file .srt (chấp nhận cả khi người dùng copy-paste từ ChatGPT có dính ```srt)."""
    fenced = re.findall(r"^```(?:srt)?[ \t]*\r?\n(.*?)^```[ \t]*\r?$", srt_text, flags=re.MULTILINE | re.DOTALL | re.IGNORECASE)
    # Bảng vai và ghi chú cần nghe lại nằm ngoài khối SRT, kể cả khi liền ngay sau dấu ```.
    cleaned = "\n\n".join(fenced) if fenced else re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", srt_text.strip(), flags=re.MULTILINE)
    time_re = re.compile(
        r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
    )

    def _to_sec(h, m, s, ms):
        ms_val = int(ms.ljust(3, "0")[:3])
        return int(h) * 3600 + int(m) * 60 + int(s) + ms_val / 1000.0

    blocks = re.split(r"\r?\n\s*\r?\n", cleaned.strip())
    segments: List[Dict[str, Any]] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        ts_idx = -1
        ts_match = None
        for i, ln in enumerate(lines):
            m = time_re.search(ln)
            if m:
                ts_idx = i
                ts_match = m
                break
        if ts_match is None:
            continue
        start = _to_sec(*ts_match.groups()[:4])
        end = _to_sec(*ts_match.groups()[4:])
        text_lines = [ln for ln in lines[ts_idx + 1 :] if not DIRECTIVE_RE.match(ln) and not CAST_DIRECTIVE_RE.match(ln)]
        text = " ".join(text_lines).strip()
        if text:
            segments.append({"id": len(segments) + 1, "start": start, "end": end, "text": text})
    return segments
