"""Căn chỉnh mốc thời gian ASR tiếng Trung chuẩn từng khung hình (Wav2Vec2 CTC Forced Alignment + Acoustic Onset/Offset Snap).

Giải quyết triệt để 3 lỗi kinh điển của Whisper trên phim dài (nhất là phim kinh dị nhiều im lặng/nhạc nền):
1. Câu đầu bị kéo sớm về 00:00:00 dù đầu phim chỉ có im lặng/nhạc nền.
2. Trôi mốc thời gian (drift) trên các đoạn phim dài 30-60 phút.
3. Khung thời gian câu bị giãn rộng sang khoảng lặng trước/sau lời nói thật.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

import numpy as np


DEFAULT_ZH_CTC_MODEL = "jonatasgrosman/wav2vec2-large-xlsr-53-chinese-zh-cn"
_HANZI_RE = re.compile(r"[\u4e00-\u9fff]")
LONG_WHISPER_CUE_SEC = 12.0
_TimedWord = Tuple[str, float, float]


def _viterbi_ctc_align(
    log_probs: np.ndarray,
    token_ids: List[int],
    blank_id: int = 0,
) -> Optional[List[Tuple[int, int]]]:
    """Viterbi CTC forced alignment thuần NumPy (không phụ thuộc phiên bản torchaudio).

    Tham số:
        log_probs: mảng shape (T, V) log-softmax theo từng khung thời gian (~20ms/khung).
        token_ids: danh sách ID ký tự (không chứa blank_id).
        blank_id: ID của ký tự blank trong vocabulary Wav2Vec2.

    Trả về danh sách (start_frame, end_frame_exclusive) ứng với từng token, hoặc None nếu không hợp lệ.
    """
    T, V = log_probs.shape
    N = len(token_ids)
    if T <= 0 or N == 0 or T < N:
        return None
    if any(t < 0 or t >= V or t == blank_id for t in token_ids):
        return None

    # Chuỗi trạng thái mở rộng: [b, c0, b, c1, b, ..., c_{N-1}, b] dài S = 2*N + 1
    S = 2 * N + 1
    ext = np.full(S, blank_id, dtype=np.int32)
    ext[1::2] = np.asarray(token_ids, dtype=np.int32)

    neg_inf = -1e30
    dp = np.full((T, S), neg_inf, dtype=np.float64)
    bp = np.zeros((T, S), dtype=np.int32)

    dp[0, 0] = float(log_probs[0, ext[0]])
    if S > 1:
        dp[0, 1] = float(log_probs[0, ext[1]])

    # Vector hóa vòng lặp qua S cho từng bước t (cực nhanh: 1 câu 4s chỉ có T~200, S~40)
    idx_s = np.arange(S, dtype=np.int32)
    can_skip = np.zeros(S, dtype=bool)
    for s in range(2, S):
        if ext[s] != blank_id and ext[s] != ext[s - 2]:
            can_skip[s] = True

    for t in range(1, T):
        prev = dp[t - 1]
        best_val = prev.copy()
        best_src = idx_s.copy()

        # Chuyển từ s-1 -> s
        cand1 = np.full(S, neg_inf, dtype=np.float64)
        cand1[1:] = prev[:-1]
        better1 = cand1 > best_val
        best_val[better1] = cand1[better1]
        best_src[better1] = idx_s[better1] - 1

        # Bỏ qua blank: s-2 -> s khi ext[s] != blank và ext[s] != ext[s-2]
        cand2 = np.full(S, neg_inf, dtype=np.float64)
        cand2[2:] = prev[:-2]
        better2 = can_skip & (cand2 > best_val)
        best_val[better2] = cand2[better2]
        best_src[better2] = idx_s[better2] - 2

        emit = log_probs[t, ext]
        dp[t] = best_val + emit
        bp[t] = best_src

    end_state = S - 1 if dp[T - 1, S - 1] >= dp[T - 1, S - 2] else S - 2
    if dp[T - 1, end_state] <= neg_inf / 2:
        return None

    path = np.empty(T, dtype=np.int32)
    cur = end_state
    for t in range(T - 1, -1, -1):
        path[t] = cur
        cur = int(bp[t, cur])

    spans: List[Tuple[int, int]] = []
    for k in range(N):
        target_state = 2 * k + 1
        frames = np.where(path == target_state)[0]
        if frames.size == 0:
            return None
        spans.append((int(frames[0]), int(frames[-1]) + 1))
    return spans


def align_segments_wav2vec2_zh(
    audio_16k: np.ndarray,
    segments: List[Dict[str, Any]],
    *,
    sr: int = 16000,
    device: str = "cuda",
    model_id: str = DEFAULT_ZH_CTC_MODEL,
    search_pad_sec: float = 1.6,
) -> Tuple[List[Dict[str, Any]], int]:
    """Căn chỉnh mốc thời gian từng câu tiếng Trung bằng Wav2Vec2 CTC (chuẩn ~20-40ms như WhisperX).

    Hoạt động trực tiếp trên PyTorch + `transformers` đã cài sẵn (không cần cài `whisperx`/`pyannote` gây xung đột Python 3.13).
    Trả về (danh_sách_segments_đã_căn, số_câu_căn_thành_công).
    """
    if not segments or audio_16k is None or len(audio_16k) < sr // 5:
        return [dict(s) for s in segments], 0

    import torch
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor

    use_cuda = (device == "cuda") and torch.cuda.is_available()
    torch_dev = torch.device("cuda" if use_cuda else "cpu")

    processor = Wav2Vec2Processor.from_pretrained(model_id)
    model = Wav2Vec2ForCTC.from_pretrained(model_id).to(torch_dev)
    model.eval()

    vocab = processor.tokenizer.get_vocab()
    blank_id = int(getattr(processor.tokenizer, "pad_token_id", 0) or 0)
    total_dur = len(audio_16k) / float(sr)
    out_segs: List[Dict[str, Any]] = [dict(s) for s in segments]
    aligned_count = 0

    try:
        with torch.inference_mode():
            for i, seg in enumerate(out_segs):
                txt = str(seg.get("text", "")).strip()
                chars = _HANZI_RE.findall(txt)
                token_ids = [int(vocab[ch]) for ch in chars if ch in vocab and int(vocab[ch]) != blank_id]
                if not token_ids:
                    continue

                orig_s = max(0.0, float(seg["start"]))
                orig_e = min(total_dur, max(orig_s + 0.15, float(seg["end"])))
                prev_end = float(out_segs[i - 1]["end"]) if i > 0 else 0.0
                next_start = float(out_segs[i + 1]["start"]) if (i + 1 < len(out_segs)) else total_dur

                # Giới hạn cửa sổ tìm kiếm không xâm lấn sâu sang câu kế tiếp
                win_s = max(0.0, max(prev_end - 0.15, orig_s - search_pad_sec))
                win_e = min(total_dur, min(next_start + 0.25, orig_e + search_pad_sec))
                if win_e - win_s < 0.25:
                    continue

                s_idx = int(round(win_s * sr))
                e_idx = int(round(win_e * sr))
                chunk = np.ascontiguousarray(audio_16k[s_idx:e_idx], dtype=np.float32)
                if len(chunk) < int(sr * 0.20):
                    continue

                inputs = processor(chunk, sampling_rate=sr, return_tensors="pt", padding=False)
                logits = model(inputs.input_values.to(torch_dev)).logits[0]
                log_probs = torch.log_softmax(logits, dim=-1).float().cpu().numpy()

                T = log_probs.shape[0]
                if T < len(token_ids):
                    continue
                spans = _viterbi_ctc_align(log_probs, token_ids, blank_id=blank_id)
                if not spans:
                    continue

                sec_per_frame = (len(chunk) / float(sr)) / float(T)
                new_s = win_s + spans[0][0] * sec_per_frame
                new_e = win_s + spans[-1][1] * sec_per_frame
                # Bù nhẹ biên phụ âm đầu/đuôi âm cuối (~40ms/60ms) để không cắt hụt đầu chữ
                new_s = max(win_s, new_s - 0.04)
                new_e = min(win_e, new_e + 0.06)

                if new_e > new_s + 0.12 and new_s >= prev_end - 0.02:
                    seg["start"] = round(max(prev_end, new_s), 3)
                    seg["end"] = round(max(seg["start"] + 0.12, new_e), 3)
                    aligned_count += 1
    finally:
        del model
        del processor
        if use_cuda:
            torch.cuda.empty_cache()

    return out_segs, aligned_count


def snap_segments_to_voice_activity(
    audio_16k: np.ndarray,
    segments: List[Dict[str, Any]],
    *,
    sr: int = 16000,
    frame_ms: float = 10.0,
    lead_pad_sec: float = 0.04,
    tail_pad_sec: float = 0.07,
    max_expand_sec: float = 0.25,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Khóa mốc start/end sát đúng biên năng lượng tiếng nói thật trên vocals.wav (kiểu Stable-TS suppress_silence).

    Đảm bảo tuyệt đối:
    - KHÔNG BAO GIỜ đọc sớm trong khoảng im lặng đầu phim (00:00:00 -> khi diễn viên thực sự cất tiếng).
    - KHÔNG kéo đuôi sang khoảng im lặng sau câu nói.
    - KHÔNG chồng chéo mốc giữa các câu liền kề.
    """
    if not segments or audio_16k is None or len(audio_16k) < sr // 5:
        return [dict(s) for s in segments], {"trimmed_starts": 0, "trimmed_ends": 0, "avg_shift_ms": 0.0}

    wav = np.asarray(audio_16k, dtype=np.float32)
    if wav.ndim > 1:
        wav = wav.mean(axis=1)
    total_dur = len(wav) / float(sr)

    hop = max(1, int(round(sr * (frame_ms / 1000.0))))
    n_frames = len(wav) // hop
    if n_frames <= 0:
        return [dict(s) for s in segments], {"trimmed_starts": 0, "trimmed_ends": 0, "avg_shift_ms": 0.0}

    trimmed = wav[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)

    # Ngưỡng nền thích ứng theo toàn track giọng sạch (vocals.wav có nền rất êm)
    global_p15 = float(np.percentile(rms, 15))
    global_p90 = float(np.percentile(rms, 90))
    base_floor = max(0.004, min(0.035, global_p15 * 2.8 + global_p90 * 0.04))

    out_segs: List[Dict[str, Any]] = [dict(s) for s in segments]
    trimmed_starts = 0
    trimmed_ends = 0
    shifts_ms: List[float] = []

    for i, seg in enumerate(out_segs):
        orig_s = max(0.0, min(total_dur, float(seg["start"])))
        orig_e = max(orig_s + 0.12, min(total_dur, float(seg["end"])))
        prev_end = float(out_segs[i - 1]["end"]) if i > 0 else 0.0
        next_start = float(out_segs[i + 1]["start"]) if (i + 1 < len(out_segs)) else total_dur

        f_s = max(0, min(n_frames - 1, int(math.floor(orig_s / (frame_ms / 1000.0)))))
        f_e = max(f_s + 1, min(n_frames, int(math.ceil(orig_e / (frame_ms / 1000.0)))))
        seg_rms = rms[f_s:f_e]
        if seg_rms.size == 0:
            continue

        seg_peak = float(np.max(seg_rms))
        if seg_peak < base_floor * 0.8:
            # Đoạn gần như im lặng hoàn toàn -> giữ nguyên để tránh méo
            seg["start"] = round(max(prev_end, orig_s), 3)
            seg["end"] = round(max(seg["start"] + 0.12, orig_e), 3)
            continue

        # Ngưỡng động theo chính câu đó (12% đỉnh năng lượng câu, không thấp hơn ngưỡng nền)
        thr = max(base_floor, seg_peak * 0.12)
        active = np.where(seg_rms >= thr)[0]
        if active.size == 0:
            continue

        first_f = f_s + int(active[0])
        last_f = f_s + int(active[-1]) + 1

        # Nếu câu bị cắt sát biên đầu/cuối khi đang nói dở -> cho phép mở nhẹ tối đa max_expand_sec
        expand_f = int(round(max_expand_sec / (frame_ms / 1000.0)))
        if active[0] == 0 and first_f > 0:
            prev_limit_f = int(math.ceil(prev_end / (frame_ms / 1000.0)))
            k = first_f - 1
            while k >= max(prev_limit_f, first_f - expand_f) and rms[k] >= thr:
                first_f = k
                k -= 1
        if active[-1] == seg_rms.size - 1 and last_f < n_frames:
            next_limit_f = int(math.floor(next_start / (frame_ms / 1000.0)))
            k = last_f
            while k < min(next_limit_f, last_f + expand_f) and rms[k] >= thr:
                last_f = k + 1
                k += 1

        new_s = max(prev_end, first_f * (frame_ms / 1000.0) - lead_pad_sec)
        new_e = min(next_start if i + 1 < len(out_segs) else total_dur, last_f * (frame_ms / 1000.0) + tail_pad_sec)
        if new_e <= new_s + 0.12:
            new_e = min(total_dur, new_s + max(0.15, orig_e - orig_s))

        if new_s > orig_s + 0.08:
            trimmed_starts += 1
        if new_e < orig_e - 0.08:
            trimmed_ends += 1
        shifts_ms.append(abs(new_s - orig_s) * 1000.0)

        seg["start"] = round(new_s, 3)
        seg["end"] = round(max(new_s + 0.12, new_e), 3)

    stats = {
        "trimmed_starts": trimmed_starts,
        "trimmed_ends": trimmed_ends,
        "avg_shift_ms": round(float(np.mean(shifts_ms)), 1) if shifts_ms else 0.0,
    }
    return out_segs, stats


def _timed_words(words: Iterable[Any], offset: float = 0.0) -> List[_TimedWord]:
    result = []
    for word in words:
        text = str(getattr(word, "word", "") or "")
        start = getattr(word, "start", None)
        end = getattr(word, "end", None)
        if text.strip() and start is not None and end is not None:
            start, end = float(start) + offset, float(end) + offset
            if math.isfinite(start) and math.isfinite(end) and end >= start:
                result.append((text, start, end))
    return result


def _split_long_whisper_cue(
    cue: Dict[str, Any], timed_words: List[_TimedWord],
) -> List[Dict[str, Any]]:
    """Tách ở biên từ và giữ nguyên chữ của cue gốc."""
    text = str(cue["text"])
    positions = [i for i, char in enumerate(text) if char.isalnum()]
    words = []
    offsets = [0]
    recognized = []
    for word, start, end in timed_words:
        chars = "".join(char for char in word if char.isalnum())
        if chars:
            recognized.append(chars)
            offsets.append(offsets[-1] + len(chars))
            words.append((start, end))
    if len(words) < 2 or "".join(recognized) != "".join(text[i] for i in positions):
        return [cue]

    if any(
        following[0] < previous[0] or following[1] < previous[1]
        for previous, following in zip(words, words[1:])
    ):
        return [cue]

    text_bounds = [0, *(positions[i] for i in offsets[1:-1]), len(text)]
    cue_start, cue_end = float(cue["start"]), float(cue["end"])
    parts = []
    first = 0
    while first < len(words):
        start = max(cue_start, words[first][0])
        last = len(words)
        if min(cue_end, words[-1][1]) - start > 10.0:
            candidates = []
            for split in range(first + 1, len(words)):
                end = min(words[split - 1][1], words[split][0])
                span = end - start
                if span > 10.0:
                    break
                if span < 0.12:
                    continue
                suffix = text[text_bounds[split - 1]:text_bounds[split]].rstrip()
                gap = words[split][0] - words[split - 1][1]
                at_sentence = suffix.endswith(tuple("。！？!?…"))
                at_clause = suffix.endswith(tuple("，、；：,;:"))
                good_span = span >= 2.0 and cue_end - words[split][0] >= 0.75
                natural_break = 2 if at_sentence or gap >= 0.24 else int(at_clause)
                candidates.append(((good_span, natural_break, -abs(span - 7.0)), split))
            if not candidates:
                return [cue]
            last = max(candidates)[1]

        end = min(cue_end, words[last - 1][1])
        if last < len(words):
            end = min(end, words[last][0])
        if end < start + 0.08 or end - start > 10.0:
            return [cue]
        parts.append({
            **cue,
            "start": round(start, 3),
            "end": round(end, 3),
            "text": text[text_bounds[first]:text_bounds[last]].strip(),
        })
        first = last
    return parts


def repair_cached_whisper_cues(
    segments: List[Dict[str, Any]],
    recognize_window: Callable[[float, float], Iterable[Any]],
) -> Tuple[List[Dict[str, Any]], List[int], List[int]]:
    """Dùng mốc từ nhận diện trong từng vùng dài để chia transcript đã lưu."""
    out = []
    repaired = []
    unresolved = []
    for segment in segments:
        start, end = float(segment["start"]), float(segment["end"])
        if end - start <= LONG_WHISPER_CUE_SEC:
            out.append(segment)
            continue

        offset = max(0.0, start - 0.35)
        words = []
        for raw in recognize_window(offset, end + 0.35):
            words.extend(_timed_words(getattr(raw, "words", None) or (), offset))
        inside = [word for word in words if start <= (word[1] + word[2]) / 2 < end]
        parts = _split_long_whisper_cue(segment, inside)
        if parts == [segment]:
            unresolved.append(segment["id"])
        else:
            repaired.append(segment["id"])
        out.extend(parts)

    if repaired:
        out = [{**segment, "id": i} for i, segment in enumerate(out, 1)]
    return out, repaired, unresolved


def extract_whisper_word_refined_segments(raw_segments: Any) -> List[Dict[str, Any]]:
    """Chuyển đầu ra Faster-Whisper (đã bật word_timestamps=True) sang danh sách segment chuẩn mốc từ đầu/cuối.

    Nếu Faster-Whisper trả về danh sách `s.words`, lấy trực tiếp `words[0].start` và `words[-1].end`
    thay vì mốc thô của block 30 giây (vốn hay bị kéo về 00:00:00 ở câu mở đầu).
    """
    out: List[Dict[str, Any]] = []
    for s in raw_segments:
        txt = str(getattr(s, "text", "") or "").strip()
        if not txt:
            continue
        start_t = float(getattr(s, "start", 0.0))
        end_t = float(getattr(s, "end", start_t + 0.3))
        words = _timed_words(getattr(s, "words", None) or ())
        if words:
            w_start, w_end = words[0][1], words[-1][2]
            if w_end > w_start + 0.04:
                start_t, end_t = w_start, w_end
        cue = {
            "start": round(max(0.0, start_t), 3),
            "end": round(max(start_t + 0.08, end_t), 3),
            "text": txt,
        }
        if cue["end"] - cue["start"] > LONG_WHISPER_CUE_SEC:
            out.extend(_split_long_whisper_cue(cue, words))
        else:
            out.append(cue)
    return [{**cue, "id": i} for i, cue in enumerate(out, 1)]
