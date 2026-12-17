"""Cầu nối 0đ cho quy trình dùng ChatGPT Web (Xuất Prompt chuẩn -> Bạn dán GPT -> Lưu lại Drive -> Colab chạy tiếp)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from .checkpoint import JobCheckpoint, StaleTranslationError, hash_file
from .script_parser import fmt_srt_time, parse_srt


def read_playbook_sections(workspace_root: str | Path) -> str:
    """Đọc nội dung 02_playbook.md (nếu có) để tự động bơm Ban List & Few-Shot vào Prompt."""
    candidates = [
        Path(workspace_root) / "studio/02_playbook.md",
        Path(workspace_root).parent / "studio/02_playbook.md",
    ]
    for p in candidates:
        if p.exists():
            return p.read_text(encoding="utf-8")
    return ""


def mine_youtube_outlier(url: str, max_comments: int = 50) -> Dict[str, Any]:
    """Dùng yt-dlp kéo metadata công khai & Top bình luận thật của 1 video YouTube (không tải video)."""
    import yt_dlp  # type: ignore

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "getcomments": True,
        "extractor_args": {
            "youtube": {
                "max_comments": [str(max_comments), "all", "0", "0"],
                "comment_sort": ["top"],
            }
        },
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    comments_raw = info.get("comments") or []
    top_comments = []
    for c in comments_raw[:max_comments]:
        txt = re.sub(r"\s+", " ", str(c.get("text") or "")).strip()
        if txt:
            top_comments.append({
                "likes": c.get("like_count", 0) or 0,
                "text": txt[:400],
            })

    views = info.get("view_count") or 0
    subs = info.get("channel_follower_count") or 0
    ratio = round(views / subs, 2) if (views and subs) else None

    return {
        "url": url,
        "title": info.get("title", ""),
        "channel": info.get("channel", ""),
        "duration_min": round((info.get("duration") or 0) / 60.0, 1),
        "views": views,
        "channel_subs": subs,
        "views_per_sub": ratio,
        "upload_date": info.get("upload_date", ""),
        "description_head": (info.get("description") or "")[:600],
        "comments": top_comments,
    }


def export_horror_prompt_pack(
    workspace_root: str | Path,
    episode_dir: str | Path,
    topic_hint: str = "Ca trực đêm / Quy tắc quái đàm bối cảnh đời thường Việt Nam",
    outlier_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Path]:
    """Tạo trọn bộ 6 file Prompt sẵn sàng copy-paste sang ChatGPT theo chuẩn Knowledge Base v2.1."""
    out_dir = Path(episode_dir) / "prompts_for_gpt"
    out_dir.mkdir(parents=True, exist_ok=True)
    playbook = read_playbook_sections(workspace_root)

    prompts: Dict[str, str] = {}

    if outlier_data:
        cmts = "\n".join(
            f"- ({c['likes']} likes) {c['text']}" for c in outlier_data.get("comments", [])[:40]
        )
        prompts["01_prompt_outlier.txt"] = f"""Vai trò: nhà nghiên cứu khán giả YouTube ngách truyện kể kinh dị tiếng Việt.
Chỉ dựa trên dữ liệu thực tế dưới đây, tuyệt đối không bịa thêm:

Tiêu đề: {outlier_data.get('title')}
Kênh: {outlier_data.get('channel')} | Sub: {outlier_data.get('channel_subs')} | Views: {outlier_data.get('views')} | Views/Sub: {outlier_data.get('views_per_sub')} | Thời lượng: {outlier_data.get('duration_min')} phút
Mô tả ngắn: {outlier_data.get('description_head')}

Top bình luận thật:
{cmts}

Hãy phân tích ngắn gọn:
1. Lời hứa khiến người lạ bấm vào trong 2 giây là gì?
2. Khán giả khen cụ thể điểm nào (cảm xúc, tình tiết, giọng, âm thanh)?
3. Khán giả chê / khó chịu điểm nào? -> Chuyển thành "cơ hội làm tốt hơn" cho kênh của tôi.
4. Rút ra tối đa 2 quy tắc áp dụng cụ thể.
"""

    prompts["02_prompt_packaging.txt"] = f"""Vai trò: chuyên gia đóng gói nội dung YouTube cho kênh kể chuyện kinh dị hư cấu không lộ mặt (khán giả Việt Nam nghe buổi tối, dài 10-15 phút).
Bối cảnh muốn khai thác: {topic_hint}

Yêu cầu: Tạo 10 ý tưởng Packaging HOÀN TOÀN NGUYÊN BẢN (không chép nhân vật/tình tiết từ tác phẩm khác).
Với mỗi ý tưởng trả về đúng 4 dòng:
- Tiêu đề (tối đa 75 ký tự, đời thường VN, gây tò mò trong 2 giây, không mùi tiểu thuyết dịch)
- Thumbnail (chỉ mô tả 1 khung cảnh POV/đồ vật + tối đa 3-4 chữ ngắn)
- Hook 15 giây đầu (1-2 câu văn nói khẳng định ngay lời hứa tiêu đề)
- Lõi xung đột & cái giá nhân vật phải trả (1 câu)
"""

    prompts["03_prompt_beatsheet.txt"] = """Vai trò: biên kịch truyện audio kinh dị kịch tính.
Dựa trên Packaging tôi chọn bên dưới, hãy lập Beat Sheet cho tập dài 10-12 phút (~1.900 từ), kể ngôi thứ nhất (POV):

1. 0:00–0:30 (Hook ~90 từ): Vào thẳng bất thường/vật chứng/cảnh báo khớp 100% tiêu đề. Cấm chào hỏi.
2. 0:30–2:30 (Neo đời thực + Dấu hiệu #1 ~330 từ): 2-3 chi tiết giác quan đời thường VN + dấu hiệu lệch chuẩn #1.
3. 2:30–6:00 (Leo thang + Quy luật ~600 từ): 2 thử nghiệm giải thích hợp lý bị phá vỡ -> quy luật lộ diện (mỗi quy tắc nêu ra BẮT BUỘC phải có chức năng/hậu quả).
4. 6:00–9:30 (Trả giá + Cú ngoặt ~600 từ): Nhân vật chủ động lựa chọn đánh đổi -> cú ngoặt hợp lý dựa trên manh mối đã gieo ở phần 2-3 (chỉ rõ vị trí gieo manh mối).
5. 9:30–11:30 (Kết + Dư âm ~300 từ): Giải quyết trọn vẹn xung đột chính, chừa 1 chi tiết ám ảnh, không thuyết giáo.

Kiểm tra lỗ hổng timeline & logic trước khi trả lời.
[DÁN 1 PACKAGING BẠN ĐÃ CHỌN TỪ BƯỚC 2 VÀO ĐÂY]
"""

    prompts["04_prompt_draft_fewshot.txt"] = f"""Vai trò: người kể chuyện tiếng Việt tự nhiên, chuyên viết kịch bản nghe bằng tai (audio storytelling).
Hãy viết ĐÚNG phân đoạn tôi chỉ định (450–600 từ/lần; chia làm 3-4 lượt để giữ chi tiết đậm đặc, KHÔNG tóm tắt nửa sau).

Yêu cầu bắt buộc:
- Văn nói đời thường Việt Nam, câu ngắn (đa dạng nhịp câu, ưu tiên dưới 22 từ/câu), dễ đọc to.
- Tả chi tiết giác quan cụ thể (âm thanh, ánh sáng, mùi, giờ giấc), không tả cảm xúc trừu tượng.
- Tuyệt đối tuân thủ Playbook (Ban List & Văn mẫu nhịp kể) dưới đây:

--- PLAYBOOK ---
{playbook[:4500]}
--- HẾT PLAYBOOK ---

Hãy viết: [GHI PHẦN MUỐN VIẾT, VD: Phần 1 & Phần 2 (khoảng 450 từ)]
[DÁN BEAT SHEET TỪ BƯỚC 3 + TÓM TẮT ĐOẠN TRƯỚC NẾU ĐANG VIẾT PHẦN 3-5]
"""

    prompts["05_prompt_story_critic_v21.txt"] = """Vai trò: biên tập viên truyện audio độc lập, khó tính, không tâng bốc (Story Critic & Logic Validator v2.1).
Đọc Tiêu đề, Beat Sheet và toàn bộ bản nháp kịch bản bên dưới. Không chấm retention giả thành dữ liệu thật.

Hãy thực hiện đúng 6 mục:
1. Trải nghiệm người nghe lần đầu: điểm hút, khoảng trũng, câu hỏi bị bỏ ngỏ.
2. Lập bảng Timeline (mốc giờ - sự kiện), vị trí đồ vật, nhân vật biết gì ở từng thời điểm.
3. Lập bảng Quy tắc - Điều kiện - Hậu quả - Vai trò ở cao trào (đánh dấu quy tắc thừa).
4. Lập bảng Bí ẩn/Lời hứa - Manh mối đã gieo - Payoff. Đánh dấu twist thiếu căn cứ.
5. Liệt kê lỗi theo mức Critical / Major / Minor kèm vị trí và cách sửa cụ thể (không biến tình huống điện/ngập nguy hiểm thành hướng dẫn thực tế).
6. Kết luận PASS hay REVISE (chỉ PASS khi còn 0 lỗi Critical/Major). Nếu REVISE, viết lại các đoạn cần sửa và rà lại toàn văn.

[DÁN TIÊU ĐỀ + BEAT SHEET + TOÀN BỘ BẢN NHÁP KỊCH BẢN VÀO ĐÂY]
"""

    prompts["06_prompt_audio_pass_colab_tags.txt"] = """Vai trò: đạo diễn âm thanh & chuẩn hóa kịch bản cho hệ thống dựng phim tự động Colab (`NB02`).
Từ kịch bản ĐÃ ĐƯỢC DUYỆT bên dưới, hãy:
1. Chuyển mượt toàn bộ câu cứng/dài thành văn nói tự nhiên (dưới 22 chữ/câu), bỏ sạch từ cấm AI, đổi đơn vị/giờ khó đọc sang tiếng Việt tự nhiên (`02:15` -> `hai giờ mười lăm phút`, `40cm` -> `bốn mươi phân`, `B2` -> `Bê hai`). TUYỆT ĐỐI không rút gọn hay tóm tắt nửa sau (nếu dài >1.800 từ, xuất từng phần 1.500–2.000 từ rồi dừng để chờ tôi gõ "Tiếp tục", không lặp header).
2. CẤM dùng Markdown trong lời kể (`**`, `*`, `_`, `>`, `- `, `1.`). Chỉ xuất văn xuôi sạch và dấu câu bình thường.
3. Gắn ĐÚNG cú pháp thẻ trên DÒNG RIÊNG (CẤM thêm chú thích phía sau bất kỳ thẻ `[...]` nào, CẤM bịa thẻ lạ ngoài danh sách):
   - Trên cùng file (Colab tự cấu hình toàn bộ tập mà không cần gõ tay):
     [TITLE: Tiêu đề YouTube đầy đủ của tập truyện | ĐÊM LẠNH]
     [THUMB: 3-5 CHỮ NGẮN IN HOA CHO THUMBNAIL]
     [BADGE: NHÃN ĐỎ NGẮN 2-4 CHỮ]
     [NARRATOR: Quang Sơn]
     [RADIO_VOICE: Hải Đăng]
     [ALT_VOICE: Ngọc Huyền]
     [PITCH: -0.5]
     [SPEED: 0.94]
     [AUDIO_STYLE: heavy]
     [MUSIC: starter_heavy_horror_drone.wav]   (chọn 1 file có .wav: starter_heavy_horror_drone.wav | starter_horror_tension_pulse.wav | starter_horror_ghost_piano.wav | starter_dark_drone.wav)
     [AMBIENCE: mua_dem.wav]                   (chọn 1: mua_dem.wav | den_re.wav | gio_dem.wav | phong_kin_am.wav | none)
     [OVERLAY: film_grain]                     (chọn 1: film_grain | cctv | none; nếu cctv thêm [CCTV: CAM-04  TEN-DIA-DIEM])
     [DESCRIPTION: 2-3 câu mô tả ngắn chuẩn đăng YouTube trên cùng 1 dòng]
     [TAGS: truyen kinh di, truyen ma dem khuya, dem lanh, quy tac quai dam]
   - Chia 4–5 cảnh (truyện <2.000 từ) hoặc 6–9 cảnh (2.000–6.000 từ). Mô tả NGẮN 15–28 từ tiếng Anh tập trung bối cảnh & vật thể VN (KHÔNG lặp cụm style vì SDXL đã tự nối sẵn; cảnh 01 làm nền Thumbnail nên cần khung hình tối gọn dễ đọc chữ):
     [SCENE: 01 | Old Vietnamese apartment basement security booth, yellow desk lamp over thermal ticket printer, dark corridor behind scratched glass]
   - Khoảng lặng hồi hộp: [NGHỈ 1.2s] hoặc [NGHỈ 1.8s]
   - Ngắt nhạc đột ngột trước cú ngoặt (3–4 lần đắt giá nhất; đặt [SFX: riser_cang] trước và [NGHỈ 0.8s] sau nếu muốn im hẳn): [NHẠC TẮT 2.0s]
   - Đổi chất giọng (BẮT BUỘC trả về [VOICE: narrator] ngay khi hết đoạn): [VOICE: radio], [VOICE: whisper], [VOICE: alt]
   - Tiếng động SFX (mật độ ~1 SFX mỗi 150–250 từ, tên KHÔNG DẤU nối gạch dưới `_`):
     + 24 tiếng có sẵn: go_cua, buoc_chan, go_bon_nhip, nhip_tim, boom_impact, stinger_giat, sub_drop, riser_cang, static_glitch, cua_keo_ket, khoa_cua_lach_cach, tieng_rac, tieng_tho, tieng_keo_le, tieng_cao_tuong, kim_loai_roi, den_tat_bup, nuoc_nho_giot, quat_tran_keu, chuong_dien_thoai_rung, may_nhip_tim_bip, gio_rit_khe_cua, sam_xa, dong_ho_tich_tac -> [SFX: go_cua]
     + Tối đa 2–3 SFX đặc thù riêng/tập chưa có ở trên, viết kèm mô tả tiếng Anh ngắn sau `|` để AI AudioLDM trên Colab tự tạo: [SFX: ten_khong_dau | short realistic horror foley in English]

Chỉ trả về DUY NHẤT bản kịch bản sạch hoàn chỉnh trong 1 khối ```markdown ... ``` để tôi lưu thẳng thành file `final_script.md`.
[DÁN KỊCH BẢN ĐÃ QUA STORY CRITIC VÀO ĐÂY]
"""

    saved: Dict[str, Path] = {}
    for fname, content in prompts.items():
        p = out_dir / fname
        p.write_text(content, encoding="utf-8")
        saved[fname] = p
    print(f"[GPT BRIDGE] Đã xuất {len(saved)} file prompt sẵn sàng gửi ChatGPT tại: {out_dir}")
    return saved


REMAKE_STYLE_GUIDES: Dict[str, str] = {
    "kinh_di": (
        "Phong cách PHIM AI KINH DỊ / QUÁI ĐÀM U ÁM: câu ngắn gọn, gãy gọn, lạnh gáy và giàu sức gợi hình/âm thanh, "
        "xưng hô tự nhiên đời thường Việt Nam, giữ bầu không khí rờn rợn ám ảnh (CẤM văn phong hài hước hay giải thích sáo rỗng)."
    ),
    "tu_tien": (
        "Phong cách PHIM / HOẠT HÌNH 3D TU TIÊN · HUYỀN HUYỄN: giữ CHUẨN HÁN VIỆT cho tên riêng, cảnh giới, công pháp, pháp bảo "
        "(vd: Luyện Khí, Trúc Cơ, Kim Đan, Nguyên Anh, Hóa Thần, Độ Kiếp, Lôi Kiếp, Đan Dược, Tông Môn, Trưởng Lão...), "
        "nhưng phần lời thoại & dẫn chuyện phải sắc bén, dứt khoát, cuốn hút bằng tiếng Việt tự nhiên (KHÔNG dịch ngô nghê, KHÔNG để phiên âm Pinyin)."
    ),
    "review_cuon": (
        "Phong cách REVIEW PHIM / KỂ CHUYỆN CUỐN HÚT: câu ngắn gọn, dứt khoát, mở hook gây tò mò, "
        "nhịp kể nhanh gọn kiểu kênh review phim triệu view, dùng ngôn ngữ đời thường Việt Nam hiện đại."
    ),
    "hai_man": (
        "Phong cách HÀI HƯỚC / MẶN MÒI: cách kể dí dỏm, châm biếm nhẹ nhàng, bắt trend tự nhiên "
        "(không lạm dụng tiếng lóng thô tục), giữ nhịp punchline ngắn gọn dứt khoát."
    ),
    "ke_chuyen": (
        "Phong cách KỂ CHUYỆN CẢM XÚC / ĐỜI SỐNG: văn phong mềm mại, giàu cảm xúc, gần gũi, "
        "xưng hô tự nhiên, không kịch tính hóa quá mức."
    ),
    "kien_thuc": (
        "Phong cách KIẾN THỨC / MẸO VẶT / PHÂN TÍCH: câu rõ ý, logic, súc tích, đi thẳng vào thông tin giá trị."
    ),
}


def merge_micro_zh_segments(
    segments_zh: List[Dict[str, Any]],
    min_dur: float = 0.65,
    max_gap: float = 0.18,
    max_merged_dur: float = 4.8,
    *,
    require_same_speaker: bool = False,
) -> List[Dict[str, Any]]:
    """Gộp các mảnh Whisper tiếng Trung quá vụn (<0.65s, cách nhau <0.18s) thành câu liền mạch dễ dịch mượt."""
    if len(segments_zh) <= 1:
        return list(segments_zh)
    merged: List[Dict[str, Any]] = []
    for seg in segments_zh:
        s_t = float(seg["start"])
        e_t = float(seg["end"])
        txt = str(seg.get("text", "")).strip()
        if not txt:
            continue
        if merged:
            prev = merged[-1]
            prev_dur = float(prev["end"]) - float(prev["start"])
            cur_dur = e_t - s_t
            gap = s_t - float(prev["end"])
            combined_dur = e_t - float(prev["start"])
            same_speaker = (
                prev.get("speaker_status") == seg.get("speaker_status") == "single"
                and prev["speaker_ids"] == seg["speaker_ids"]
            )
            if (
                (prev_dur < min_dur or cur_dur < min_dur)
                and gap <= max_gap and combined_dur <= max_merged_dur
                and (not require_same_speaker or same_speaker)
            ):
                prev["end"] = round(e_t, 3)
                prev["text"] = f"{prev['text']} {txt}".strip()
                continue
        merged.append({**seg, "id": len(merged) + 1, "start": round(s_t, 3), "end": round(e_t, 3), "text": txt})
    return merged


def estimate_segment_voice_hints(
    wav_path: str | Path,
    segments_zh: List[Dict[str, Any]],
) -> Dict[int, str]:
    """Ước lượng nhanh cao độ cơ bản F0 (Nam/Nữ) của từng đoạn thoại bằng NumPy (0 thư viện nặng, ~0.2s)."""
    hints: Dict[int, str] = {}
    p = Path(wav_path)
    if not p.exists() or not segments_zh:
        return hints
    try:
        import numpy as np
        import soundfile as sf

        audio, sr = sf.read(str(p), dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        if len(audio) < sr // 4:
            return hints

        min_lag = max(1, int(sr / 330.0))  # ~330 Hz
        max_lag = max(min_lag + 2, int(sr / 75.0))  # ~75 Hz
        win_len = max(max_lag * 2, int(sr * 0.04))  # 40ms
        hop_len = max(1, int(sr * 0.02))  # 20ms

        for seg in segments_zh:
            s_idx = max(0, int(round(float(seg["start"]) * sr)))
            e_idx = min(len(audio), int(round(float(seg["end"]) * sr)))
            clip = audio[s_idx:e_idx]
            if len(clip) < win_len:
                continue
            rms_clip = float(np.sqrt(np.mean(clip ** 2)))
            if rms_clip < 0.008:
                continue
            f0_vals: List[float] = []
            # Lấy mẫu tối đa 25 khung trải đều trong câu để chạy cực nhanh
            positions = list(range(0, len(clip) - win_len + 1, hop_len))
            if len(positions) > 25:
                step = max(1, len(positions) // 25)
                positions = positions[::step][:25]
            for pos in positions:
                frame = clip[pos : pos + win_len]
                frame = frame - float(np.mean(frame))
                energy = float(np.dot(frame, frame))
                if energy < 1e-5:
                    continue
                corr = np.correlate(frame, frame, mode="full")[len(frame) - 1 :]
                r0 = float(corr[0]) + 1e-9
                seg_corr = corr[min_lag : min(max_lag, len(corr))]
                if seg_corr.size == 0:
                    continue
                peak_rel = int(np.argmax(seg_corr))
                strength = float(seg_corr[peak_rel]) / r0
                if strength >= 0.42:
                    f0 = sr / float(min_lag + peak_rel)
                    if 75.0 <= f0 <= 330.0:
                        f0_vals.append(f0)
            if len(f0_vals) >= 3:
                med_f0 = float(np.median(f0_vals))
                seg_id = int(seg.get("id", 0))
                if med_f0 <= 160.0:
                    hints[seg_id] = f"giọng trầm/Nam ~{int(round(med_f0))}Hz"
                elif med_f0 >= 182.0:
                    hints[seg_id] = f"giọng cao/Nữ ~{int(round(med_f0))}Hz"
    except Exception:
        return {}
    return hints


def _speaker_prompt_hint(segment: Dict[str, Any]) -> str:
    status = segment.get("speaker_status")
    speakers = ", ".join(segment.get("speaker_ids", []))
    if status == "single" and speakers:
        return f"Nemotron {speakers}"
    if status == "ambiguous" and speakers:
        return f"CẦN RÀ VAI: nhiều người trong block ({speakers})"
    if status == "unknown":
        return "CẦN RÀ VAI: chưa xác định người nói"
    return ""


def export_remake_translation_prompts(
    segments_zh: List[Dict[str, Any]],
    out_dir: str | Path,
    mode: str = "A",
    chunk_size: int = 100,
    syllables_per_sec: float = 3.8,
    overhead_sec: float = 0.16,
    style: str = "review_cuon",
    overlap_context_lines: int = 3,
    voice_label: str = "",
    base_speed: float = 1.0,
    multi_speaker: bool = False,
    voice_hints: Optional[Dict[int, str]] = None,
    two_voice_only: bool = False,
    allow_voice_effect_tags: bool = True,
    file_stem: str = "",
) -> List[Path]:
    """Xuất prompt dịch Trung -> Việt (hỗ trợ cả 1 giọng Review lẫn Đa nhân vật lồng tiếng phim) có đo tốc độ giọng thật."""
    if file_stem and not re.fullmatch(r"[\w-]+", file_stem):
        raise ValueError("Tên gốc của prompt chỉ dùng chữ, số, dấu gạch ngang và gạch dưới.")
    pdir = Path(out_dir) / "prompts_for_gpt"
    pdir.mkdir(parents=True, exist_ok=True)
    prompt_pattern = f"{file_stem}-part-*.txt" if file_stem else "PROMPT_DICH_*.txt"
    for stale_prompt in pdir.glob(prompt_pattern):
        stale_prompt.unlink(missing_ok=True)
    paths: List[Path] = []
    if not segments_zh:
        return paths

    syl_rate = max(2.4, min(6.2, float(syllables_per_sec)))
    style_key = str(style or "review_cuon").strip().lower()
    style_desc = REMAKE_STYLE_GUIDES.get(style_key, REMAKE_STYLE_GUIDES["review_cuon"])
    if multi_speaker:
        mode_instruction = (
            "CHẾ ĐỘ LỒNG TIẾNG PHIM ĐA NHÂN VẬT: Chuyển lời thoại sang tiếng Việt tự nhiên như phim lồng tiếng chiếu rạp/Netflix "
            "(đúng sắc thái cảm xúc, đúng xưng hô theo vai vế nhân vật, khớp khẩu hình/khung giây).\n"
            f"{style_desc}"
        )
    elif mode.upper() == "A":
        mode_instruction = (
            f"CHẾ ĐỘ A (Transformative Remake / Biên tập lại tự nhiên): Diễn đạt lại mạch lạc như lời kể tiếng Việt nguyên bản, "
            f"KHÔNG dịch bám sát từng chữ tiếng Trung, giữ khớp hoàn toàn diễn biến hình ảnh.\n{style_desc}"
        )
    else:
        mode_instruction = f"Dịch sát nghĩa, tự nhiên, đúng xưng hô.\n{style_desc}"

    n = len(segments_zh)
    eff_chunk = max(20, int(chunk_size))
    total_chunks = (n + eff_chunk - 1) // eff_chunk
    voice_note = (
        f" (đã đo thực tế trên giọng '{voice_label}' tốc độ {base_speed:.2f}x ≈ {syl_rate:.2f} âm tiết/giây)"
        if voice_label
        else f" (tốc độ đọc chuẩn ≈ {syl_rate:.2f} âm tiết/giây)"
    )
    hints_map = voice_hints or {}
    two_voice_only = multi_speaker and two_voice_only
    density_note = "Nếu câu gốc tiếng Trung nói quá dày chữ -> HÃY TÓM GỌN Ý cho vừa khung `đẹp X-Y từ` để giọng đọc Việt trôi mượt ở tốc độ đồng đều, KHÔNG bị tua nhanh giật cục!"

    if two_voice_only:
        density_note = (
            "Nếu lời Việt chỉ hơi dài, gọt cách nói cho vừa nhịp và giữ đủ ý, tên, số liệu quan trọng và cảm xúc. "
            "Nếu không thể giữ đủ nội dung trong khung, dừng và báo theo mục kiểm tra đoạn dài trước khi xuất SRT."
        )
        role_example_block = """
KIỂM TRA ĐOẠN DÀI BẤT THƯỜNG TRƯỚC KHI DỊCH
- Rà toàn bộ phần cần dịch theo lượng lời, timestamp, giới hạn từ và nhịp các block liền kề. Nếu nhiều lượt bị dồn vào một block, có dấu hiệu ghép nhầm, hoặc rõ ràng không thể giữ đủ ý khi nói vừa khung, dừng phần hiện tại. Báo từng block theo mẫu `Đoạn dài bất thường: #42 (00:02:15,800 --> 00:02:17,000, 1,2 giây) — ba câu dồn vào một khung, tối đa 4 từ`. Chờ tôi xử lý trước khi dịch hoặc xuất SRT. Giữ nguyên block và timestamp.

CHẾ ĐỘ HAI GIỌNG NAM/NỮ
- Gắn đúng một thẻ ở đầu mỗi block thoại: `[NAM1]` cho giọng Nam hoặc `[NU1]` cho giọng Nữ. Dùng chung mã cho mọi nhân vật cùng nhóm, kể cả lời dẫn. Dùng giọng đã cài trên form NB01. Không tạo mã riêng cho nhân vật, không xuất thẻ CAST và không tự chọn hay đổi giọng.
- Dùng gợi ý cao độ Nam/Nữ nếu có, rồi đối chiếu lời tự giới thiệu, xưng hô và lượt hỏi–đáp. Mã Nemotron, nếu có, chỉ giúp nối lượt nói của cùng người. Tên được gọi thường là người nghe. Giữ xưng hô theo quan hệ trong cảnh và tự sửa mã Nam/Nữ khi ngữ cảnh xác nhận gán nhầm.
- Nếu chưa chắc do gợi ý mâu thuẫn, thiếu ngữ cảnh hoặc nói chồng, chỉ dùng mã tạm khi có căn cứ nghiêng về một nhóm. Báo ngoài khối SRT theo mẫu `Cần nghe lại: #42 (00:02:15,800) — có thể đổi người giữa block`. Nếu chưa có căn cứ chọn nhóm, chờ tôi xác nhận trước khi xuất phần đó. Giữ nguyên số block và timestamp.

VIỆT HÓA LỜI THOẠI
- Viết như người Việt nói trong cảnh đó. Đổi trật tự câu, lược từ thừa và giữ ý, xưng hô, cảm xúc. Khi câu mang sắc thái cảm thán, dùng tiểu từ và dấu câu theo ngữ cảnh, ví dụ “Ở đây cũng có người leo núi à?” khi bất ngờ hỏi lại, hoặc “Ồ, ở đây cũng có người leo núi!” khi vừa phát hiện. Giữ tiếng đáp như “Ừ” khi có ý nghĩa.

VÍ DỤ ĐỊNH DẠNG SRT HAI GIỌNG:
```srt
1
00:00:01,000 --> 00:00:03,200
[NAM1] Ở đây cũng có người leo núi à?

2
00:00:03,400 --> 00:00:05,500
[NU1] Ừ, em vừa thấy họ đi qua.
```
"""
    elif multi_speaker:
        role_example_block = """
QUY TẮC PHÂN VAI ĐA NHÂN VẬT (BẮT BUỘC KHI LỒNG TIẾNG NHIỀU NGƯỜI):
- Lập bảng vai riêng cho video hiện tại. Nếu có mã `SPEAKER_00`, `SPEAKER_01` từ Nemotron, dùng chúng để nối các lượt nói của cùng người, rồi đối chiếu nội dung để gán mã vai. Dùng mã Nemotron trong phạm vi video hiện tại. Xác định tên, giới tính và độ tuổi nhân vật theo nội dung phim khi có căn cứ.
- Nếu đầu vào chỉ có chữ, suy luận theo lời tự giới thiệu, xưng hô và mạch hỏi–đáp. Cao độ, nếu có, chỉ là gợi ý phụ. Với video chia phần, dùng lại bảng vai và xưng hô của các phần trước trong cùng cuộc trò chuyện.
- Khi độ tuổi nhân vật rõ, ưu tiên mã giọng theo nhóm tuổi kể cả với vai chính. Nếu chưa rõ độ tuổi, dùng mã nam/nữ thông thường dựa vào nhân vật và ngữ cảnh.
- Gắn ĐÚNG 1 mã vai viết hoa KHÔNG DẤU, KHÔNG DẤU CÁCH, KHÔNG DẤU HAI CHẤM `:` ở đầu câu thoại (đúng cú pháp `[NAM1] Câu thoại` — CẤM viết `[NAM1]:` hay `[NAM 1]`):
  + `[NAM1]`     : Nam chính (mặc định Hải Đăng)
  + `[NU1]`      : Nữ chính (mặc định Ngọc Huyền)
  + `[NAM2]`     : Nam phụ / phản diện / đối lập (mặc định Quang Sơn)
  + `[NU2]`      : Nữ phụ (mặc định Trúc Ly)
  + `[NAM_TRE]`  : Nam trẻ (mặc định Minh Triết)
  + `[NU_TRE]`   : Nữ trẻ (mặc định Mai Anh)
  + `[NAM_GIA]`  : Nam lớn tuổi (mặc định Thiền Tâm Đức)
  + `[NU_GIA]`   : Nữ lớn tuổi (mặc định Thục Đoan)
  + `[HAI]`      : Nhân vật hài (mặc định Adam bựa)
  + `[WHISPER]`  : Lời thì thầm lạnh sát tai / giọng thực thể kinh dị (tự áp hiệu ứng thì thầm!)
  + `[RADIO]`    : Giọng qua điện thoại / bộ đàm / băng ghi âm (tự áp hiệu ứng radio!)
  + `[NARRATOR]` : Người dẫn chuyện / lời thuyết minh ngoài cảnh
- Mỗi nhân vật cần mã vai riêng, kể cả khi có cùng nhóm tuổi và giới tính. Nếu cần thêm vai hoặc đổi giọng, khai báo ở đầu phần hiện tại, trước block đầu tiên, bằng `[CAST_TENVAI: Tên Giọng]` (vd `[CAST_NAM_TRE2: Hải Đăng]`, `[CAST_NU_GIA: Thục Đoan]`). Các phần sau chỉ khai báo mã mới xuất hiện. Khi tiếp tục bản dịch cũ đã dùng `[GIA]` hoặc `[CAST_GIA: Thục Đoan]`, giữ mã vai và giọng đã chốt.

RÀ SOÁT VAI TRƯỚC KHI XUẤT SRT
- Rà lại từng câu theo mã người nói nếu có, bảng vai của video, lời tự giới thiệu, xưng hô và lượt hỏi–đáp. Phân biệt người đang nói với người được gọi tên, giữ mã vai nhất quán qua các cảnh và sửa khi có căn cứ rõ. Nếu cùng một giọng gốc lồng nhiều nhân vật, dùng ngữ cảnh để giữ đúng mã của từng nhân vật.
- Với block còn mơ hồ, nói chồng hoặc có dấu hiệu đổi người giữa block, giữ một mã cho mỗi block và liệt kê các câu cần nghe lại ở ngoài khối mã, kèm số block và timestamp. Giữ nguyên số thứ tự và timestamp trong SRT. Chỉ ghi dòng `Cần nghe lại: #... (HH:MM:SS,mmm) ...` nếu có câu cần rà.

VÍ DỤ ĐỊNH DẠNG SRT ĐA NHÂN VẬT CHUẨN:
```srt
[TITLE: Tiêu đề hấp dẫn của video]
[DESCRIPTION: 2 câu mô tả ngắn chuẩn đăng YouTube trên cùng 1 dòng.]
[TAGS: tu khoa 1, tu khoa 2, tu khoa 3]
[CAST_NAM1: Hải Đăng]
[CAST_NU1: Ngọc Huyền]
[CAST_NAM2: Quang Sơn]

1
00:00:01,000 --> 00:00:03,200
[NAM1] Cô chạy đi đâu giữa đêm thế này?

2
00:00:03,400 --> 00:00:05,500
[NU1] Anh buông tôi ra, đừng đi theo nữa!

3
00:00:05,800 --> 00:00:08,000
[WHISPER] Đừng quay đầu lại.
```
"""
    else:
        horror_fx_tip = (
            "- Riêng với phim kinh dị, bạn vẫn có thể gắn `[WHISPER]` ở đầu câu thì thầm lạnh sát tai hoặc `[RADIO]` ở đầu câu ghi âm/điện thoại (các câu kể bình thường để trống không cần thẻ).\n"
            if allow_voice_effect_tags and style_key == "kinh_di"
            else "- KHÔNG gắn bất kỳ thẻ `[...]` nào trong lời thoại.\n"
        )
        role_example_block = f"""
VÍ DỤ ĐỊNH DẠNG SRT 1 GIỌNG CHUẨN:
{horror_fx_tip}```srt
[TITLE: Tiêu đề tiếng Việt hấp dẫn của video]
[DESCRIPTION: 2 câu mô tả ngắn gợi tò mò trên cùng 1 dòng.]
[TAGS: tu khoa 1, tu khoa 2, tu khoa 3]

1
00:00:01,000 --> 00:00:03,200
Nửa đêm trên con hẻm vắng, cánh cửa sắt phòng số bốn tự mở ra.

2
00:00:03,400 --> 00:00:05,800
Không một bóng người, nhưng dưới nền gạch lại in hai dấu chân ướt.
```
"""

    for ci in range(total_chunks):
        start_idx = ci * eff_chunk
        end_idx = min(n, (ci + 1) * eff_chunk)
        sub = segments_zh[start_idx:end_idx]

        # Nếu có từ 2 phần trở lên, nhúng 3 câu cuối của phần trước làm ngữ cảnh xưng hô & mã vai (KHÔNG dịch lại)
        context_block = ""
        if ci > 0 and overlap_context_lines > 0:
            prev_ctx = segments_zh[max(0, start_idx - overlap_context_lines) : start_idx]
            ctx_lines = []
            for segment in prev_ctx:
                speaker_hint = _speaker_prompt_hint(segment) if multi_speaker else ""
                if two_voice_only and not speaker_hint:
                    speaker_hint = hints_map.get(segment["id"], "")
                speaker_note = f" [{speaker_hint}]" if speaker_hint else ""
                ctx_lines.append(f"  #{segment['id']} [{fmt_srt_time(segment['start'])}]{speaker_note}: {segment['text']}")
            extra_role_note = " & MÃ VAI [NAM1]/[NU1]..." if multi_speaker else ""
            context_block = (
                f"--- NGỮ CẢNH CUỐI PHẦN TRƯỚC (CHỈ ĐỌC ĐỂ GIỮ ĐÚNG XƯNG HÔ{extra_role_note} — KHÔNG DỊCH LẠI) ---\n"
                + "\n".join(ctx_lines)
                + "\n\n"
            )

        srt_lines = []
        for offset, seg in enumerate(sub):
            g_idx = start_idx + offset
            s_t = float(seg["start"])
            e_t = float(seg["end"])
            raw_dur = max(0.45, e_t - s_t)
            if g_idx + 1 < n:
                gap_to_next = float(segments_zh[g_idx + 1]["start"]) - s_t - 0.10
                avail_slot = max(raw_dur, min(raw_dur + 1.6, gap_to_next))
            else:
                avail_slot = raw_dur + 0.6
            avail_slot = max(0.50, avail_slot)

            net_sec = max(0.32, avail_slot - float(overhead_sec))
            max_words = max(3, int(round(net_sec * syl_rate * 0.94)))
            ideal_low = max(2, int(round(max_words * 0.72)))
            ideal_high = max(ideal_low, int(round(max_words * 0.90)))
            hint_part = ""
            if multi_speaker:
                hint_str = _speaker_prompt_hint(seg) or hints_map.get(int(seg.get("id", 0)), "")
                if hint_str:
                    hint_part = f"{hint_str} | "
            srt_lines.append(
                f"{seg['id']}\n"
                f"{fmt_srt_time(s_t)} --> {fmt_srt_time(e_t)}   [{hint_part}khung {avail_slot:.1f}s | đẹp {ideal_low}-{ideal_high} từ Việt, tối đa {max_words} từ]\n"
                f"{seg['text']}\n"
            )

        part_header = (
            f"TOÀN BỘ VIDEO ({n} câu — 1 lượt duy nhất)"
            if total_chunks == 1
            else f"Phần {ci + 1}/{total_chunks} (câu #{sub[0]['id']} đến #{sub[-1]['id']} / tổng {n} câu)"
        )
        if file_stem:
            part_stem = f"{file_stem}-part-{ci + 1:02d}"
            fname = f"{part_stem}.txt"
            out_name_hint = f"`{part_stem}.srt`"
        elif total_chunks == 1:
            fname = "PROMPT_DICH_FULL.txt"
            out_name_hint = "`translated_vi.srt`"
        else:
            fname = f"PROMPT_DICH_PART_{ci + 1:02d}_of_{total_chunks:02d}.txt"
            out_name_hint = f"`translated_part_{ci + 1:02d}.srt`"
        if total_chunks > 1:
            out_name_hint += " (hệ thống tự ghép tất cả các phần)"
        optional_header_tip = (
            "\n6. (Tùy chọn) Ngay TRÊN block số 1 (cách 1 dòng trống), bạn có thể thêm sẵn:\n"
            "   [TITLE: Tiêu đề video tiếng Việt cực cuốn]\n"
            "   [HOOK: 4-6 CHỮ IN HOA GÂY TÒ MÒ]   (chỉ dùng khi xuất video dọc 9:16; video ngang 16:9 hệ thống tự bỏ qua không đè hình)\n"
            "   [DESCRIPTION: 2 câu mô tả ngắn chuẩn đăng YouTube/TikTok trên 1 dòng]\n"
            "   [TAGS: tu khoa 1, tu khoa 2, ...]\n"
            if ci == 0
            else ""
        )
        part_roster_note = (
            "\n7. Ngoài khối SRT, ghi một dòng bảng vai của video để dùng ở phần sau (vd: `Bảng vai: SPEAKER_00 → NAM1 → Tạ Sơn`). Nếu thiếu mã người nói, ghi mã vai và tên hoặc mô tả nhân vật."
            if (multi_speaker and not two_voice_only and total_chunks > 1 and ci < total_chunks - 1)
            else ""
        )
        review_note = " Sau khối mã, thêm dòng cần nghe lại nếu có theo mục rà soát vai." if multi_speaker else ""
        role_word_note = " (không tính thẻ vai `[NAM1]`/`[NU1]` vào số từ)" if multi_speaker else ""

        prompt = f"""Vai trò: biên kịch Việt hóa & đạo diễn lồng tiếng video chuyên nghiệp (Trung -> Việt · {part_header}).
{mode_instruction}
{role_example_block}
YÊU CẦU BẮT BUỘC VỀ NHỊP ĐỌC TIẾNG VIỆT{voice_note}:
1. Giữ NGUYÊN số thứ tự và dòng timestamp `HH:MM:SS,mmm --> HH:MM:SS,mmm` (XÓA sạch phần ghi chú `[...]` bên cạnh timestamp khi trả lời).
2. TUÂN THỦ CHẶT SỐ TỪ TIẾNG VIỆT (ÂM TIẾT) GHI TRONG NGOẶC `[đẹp X-Y từ Việt, tối đa Z từ]`{role_word_note}:
   - Mỗi từ tiếng Việt (1 âm tiết) tốn ~{1.0 / syl_rate:.2f}s; mỗi dấu phẩy/chấm tạo nhịp nghỉ tương đương ~1 từ.
   - {density_note}
   - Nếu 1 câu gốc bị Whisper cắt thành 2 block liền kề -> hãy chia ý tiếng Việt mượt nối tiếp qua CẢ 2 BLOCK, tuyệt đối không dồn hết vào 1 block rồi bỏ trống block kia.
3. LỌC RÁC ẢO GIÁC & GIỮ TIẾNG HÉT GỐC:
   - Nếu gặp block rác Whisper ở đoạn nhạc không lời (`谢谢观看`, `请订阅`, `字幕由...提供`, `Amara.org`, `优优独播剧场`) -> BỎ HẲN block đó!
   - Nếu gặp block chỉ có âm thanh phi lời như tiếng hét, rên, khóc hoặc thở gấp, bỏ block đó để hệ thống giữ âm thanh gốc. Giữ tiếng đệm nếu đó là lời đáp hoặc có ý nghĩa trong câu.
   - Toàn bộ câu thoại thật TUYỆT ĐỐI không được bỏ sót hay tóm tắt.
4. Chuẩn hóa số/đơn vị sang cách đọc tiếng Việt dễ nghe cho AI đọc (vd: `100万` -> `một triệu`, `30%` -> `ba mươi phần trăm`). CẤM sót chữ tiếng Trung, CẤM Markdown (`**`, `*`), CẤM ghi chú diễn xuất trong ngoặc `(cười lớn)`, `(thở dài)` vì AI sẽ đọc to thành tiếng!
5. Đặt toàn bộ nội dung SRT chuẩn trong 1 khối mã ```srt ... ``` để tôi lưu thành file {out_name_hint}.{review_note}{optional_header_tip}{part_roster_note}

{context_block}--- BẢN GỐC TIẾNG TRUNG ---
{''.join(srt_lines)}
"""
        fp = pdir / fname
        fp.write_text(prompt, encoding="utf-8")
        paths.append(fp)

    mode_lbl = "1 giọng"
    if multi_speaker:
        mode_lbl = "Hai giọng Nam/Nữ" if two_voice_only else "Đa nhân vật"
    print(f"[GPT BRIDGE] Đã xuất {len(paths)} file prompt dịch [{mode_lbl}] ({'1 file trọn bộ' if total_chunks == 1 else f'{total_chunks} phần có ngữ cảnh nối'}) tại: {pdir}")
    return paths


def load_translated_segments(path_or_dir: str | Path) -> List[Dict[str, Any]]:
    """Đọc kết quả dịch từ ChatGPT (.srt, .json hoặc ghép nhiều file translated_part_*.srt)."""
    p = Path(path_or_dir)
    if p.is_dir():
        parts = sorted(list(p.glob("translated*.srt")) + list(p.glob("translated*.json")))
        if not parts:
            raise FileNotFoundError(f"Chưa tìm thấy file dịch (translated_vi.srt / translated_part_*.srt) trong {p}")
        merged: List[Dict[str, Any]] = []
        for fp in parts:
            merged.extend(load_translated_segments(fp))
        for i, seg in enumerate(merged, 1):
            seg["id"] = i
        return merged

    raw = p.read_text(encoding="utf-8-sig")
    if p.suffix.lower() == ".json":
        cleaned = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
        data = json.loads(cleaned)
        return data if isinstance(data, list) else data.get("segments", [])
    return parse_srt(raw)


def check_remake_translation_lineage(
    ckpt: JobCheckpoint,
    src_video: str | Path,
    zh_json: str | Path,
    translations_fp: str,
    confirm_rebind: bool = False,
) -> str:
    """Xác minh bản dịch tiếng Việt tương thích với transcript ASR mới nhất của video nguồn (R02).

    Trả về transcript_sha256 hiện tại ('NO_ASR' nếu workflow không dùng Bước 1 ASR).
    """
    src_path = Path(src_video)
    zh_path = Path(zh_json)
    cur_src_sha = hash_file(src_path)
    cur_tr_sha = hash_file(zh_path) if zh_path.exists() else "NO_ASR"

    asr_src_sha = ckpt.get_meta("asr_source_sha256")
    if asr_src_sha and cur_src_sha != asr_src_sha and not confirm_rebind:
        raise StaleTranslationError(
            f"Video nguồn '{src_path.name}' đã thay đổi sau Bước 1 (ASR). "
            f"Hãy chạy lại Bước 1 để tách lại transcript tiếng Trung (hoặc bật CONFIRM_REBIND_TRANSLATION=True nếu cố ý giữ bản dịch cũ)."
        )

    prev_lineage = ckpt.get_meta("dub_lineage")
    if isinstance(prev_lineage, dict) and cur_tr_sha != "NO_ASR":
        prev_tr = prev_lineage.get("transcript_sha256")
        prev_tfp = prev_lineage.get("translations_fp")
        if (
            prev_tr not in (None, "", "NO_ASR")
            and cur_tr_sha != prev_tr
            and translations_fp == prev_tfp
            and not confirm_rebind
        ):
            raise StaleTranslationError(
                "Transcript tiếng Trung (step1_transcript_zh.json) đã thay đổi nhưng file dịch tiếng Việt "
                "(translated_vi.srt) vẫn là bản cũ! Hãy dịch lại từ prompts_for_gpt rồi cập nhật translated_vi.srt "
                "(hoặc bật CONFIRM_REBIND_TRANSLATION=True nếu bạn cố ý ghép bản dịch cũ với video mới)."
            )

    return cur_tr_sha


def verify_remake_dub_lineage(
    ckpt: JobCheckpoint,
    src_video: str | Path,
    zh_json: str | Path,
    confirm_rebind: bool = False,
) -> None:
    """Chặn Bước 3 (Remake MP4) ghép nhầm track lồng tiếng cũ vào video có transcript ASR mới (R02)."""
    src_path = Path(src_video)
    zh_path = Path(zh_json)
    asr_src_sha = ckpt.get_meta("asr_source_sha256")
    if asr_src_sha and hash_file(src_path) != asr_src_sha and not confirm_rebind:
        raise StaleTranslationError(
            f"Video nguồn '{src_path.name}' đã thay đổi sau Bước 1 (ASR). "
            f"Hãy chạy lại Bước 1 và Bước 2 trước khi xuất video Remake."
        )

    if zh_path.exists():
        cur_tr_sha = hash_file(zh_path)
        dub_lineage = ckpt.get_meta("dub_lineage")
        dub_tr_sha = dub_lineage.get("transcript_sha256") if isinstance(dub_lineage, dict) else None
        if dub_tr_sha != cur_tr_sha:
            raise StaleTranslationError(
                "Track lồng tiếng Việt hiện có (step2_dubbed_voice.wav) không khớp với transcript mới nhất "
                "(step1_transcript_zh.json). Hãy cập nhật translated_vi.srt và chạy lại Bước 2 trước khi chạy Bước 3."
            )
