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


def parse_horror_script(script_text: str) -> Tuple[List[ScriptEvent], List[Dict[str, str]]]:
    """Chuyển kịch bản có thẻ [SCENE]/[NGHỈ]/[NHẠC TẮT]/[SFX]/[VOICE] thành chuỗi sự kiện dựng phim."""
    events: List[ScriptEvent] = []
    scenes: List[Dict[str, str]] = []
    seen_scenes: set[str] = set()

    current_voice = "narrator"
    current_scene = "01"

    for raw_line in script_text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("```") or line.startswith("---"):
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
            events.append(ScriptEvent(kind="speech", text=part, voice=current_voice, scene_id=current_scene))

    if not scenes:
        scenes.append({
            "scene_id": "01",
            "prompt": "First-person POV dim empty Vietnamese apartment hallway at 2am, flickering warm light, moody dark cinematic, no people",
        })
    return events, scenes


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
    cleaned = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", srt_text.strip(), flags=re.MULTILINE)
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
        text = " ".join(lines[ts_idx + 1 :]).strip()
        if text:
            segments.append({"id": len(segments) + 1, "start": start, "end": end, "text": text})
    return segments
