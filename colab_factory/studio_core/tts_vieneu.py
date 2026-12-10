"""Wrapper tối ưu cho VieNeu-TTS v3 Turbo (48 kHz) chạy GPU Batch trên Google Colab Free T4."""

from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np

from .checkpoint import hash_file
from .colab_env import (
    MediaValidationError,
    attempt_temp_dir,
    fast_wav_duration,
    free_vram,
    run_ffmpeg,
    staged_output,
    validate_media,
    write_pcm16_wav_atomic,
)

SAMPLE_RATE = 48000

PRESET_VOICES = [
    "Quang Sơn", "Hải Đăng", "Thiền Tâm Đức", "Thái Sơn", "Thanh Bình",
    "Minh Triết", "Minh Đức", "Phạm Tuyên", "Xuân Vĩnh", "Đức Trí",
    "Quốc Tuấn", "Adam", "Adam bựa", "Ngọc Huyền", "Trúc Ly",
    "Mai Anh", "Thùy Dung", "Ngọc Trân", "Ngọc Linh", "Đoan Trang",
    "Thục Đoan", "Mỹ Duyên", "Quỳnh Anh", "Kim Thanh",
]


def normalize_vi_text(text: str) -> str:
    """Làm sạch nhẹ văn bản tiếng Việt trước khi đưa vào VieNeu-TTS để đọc tự nhiên."""
    text = text.replace("\u201c", '"').replace("\u201d", '"').replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("…", "...").replace("–", ", ").replace("—", ", ")
    text = re.sub(r"\s+", " ", text).strip()
    # Chuẩn hóa giờ kiểu 02:17 -> 2 giờ 17
    text = re.sub(r"\b0?(\d{1,2}):00\b", r"\1 giờ", text)
    text = re.sub(r"\b0?(\d{1,2}):(\d{2})\b", r"\1 giờ \2", text)
    return text


def split_text_chunks(text: str, max_chars: int = 220) -> List[str]:
    """Tách đoạn dài thành các câu/nhóm câu ≤ max_chars để giữ ngữ điệu ổn định & tận dụng GPU batch."""
    cleaned = normalize_vi_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    sentences = re.split(r"(?<=[.!?…])\s+", cleaned)
    chunks: List[str] = []
    buf = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(sent) > max_chars:
            # Tách tiếp theo dấu phẩy nếu câu quá dài
            sub_parts = re.split(r"(?<=[,;:])\s+", sent)
            for sp in sub_parts:
                if len(buf) + len(sp) + 1 <= max_chars:
                    buf = f"{buf} {sp}".strip()
                else:
                    if buf:
                        chunks.append(buf)
                    buf = sp.strip()
        elif len(buf) + len(sent) + 1 <= max_chars:
            buf = f"{buf} {sent}".strip()
        else:
            if buf:
                chunks.append(buf)
            buf = sent
    if buf:
        chunks.append(buf)
    return chunks


def _load_wav_manifest(manifest_path: Path) -> Dict[str, Dict[str, Any]]:
    if not manifest_path.exists():
        return {}
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_wav_manifest(manifest_path: Path, data: Dict[str, Dict[str, Any]]) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = manifest_path.parent / f".{manifest_path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, manifest_path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def prepare_verified_wav_cache(
    paths: Iterable[str | Path],
    manifest_path: str | Path,
    force_rebuild: bool = False,
) -> List[Path]:
    """Kiểm toàn vẹn RIFF/PCM + digest manifest cho các chunk WAV trung gian trước khi tái sử dụng (R03).

    Mọi chunk bị cắt đuôi, hỏng header hoặc sai SHA-256 sẽ bị xóa ngay trước khi TTS/FX chạy
    để không phiên bản TTS thật hay mock nào có thể âm thầm dùng lại chunk hỏng.
    Trả về danh sách các đường dẫn cần tạo mới (đang thiếu hoặc vừa bị hủy do hỏng).
    """
    mpath = Path(manifest_path)
    manifest = {} if force_rebuild else _load_wav_manifest(mpath)
    needs_rebuild: List[Path] = []
    for raw_p in paths:
        p = Path(raw_p)
        if force_rebuild:
            p.unlink(missing_ok=True)
            needs_rebuild.append(p)
            continue
        if not p.exists():
            needs_rebuild.append(p)
            continue
        try:
            validate_media(p, kind="wav", use_ffprobe=False)
        except MediaValidationError as exc:
            print(f"[TTS-CACHE] Chunk trung gian hỏng '{p.name}' ({exc.reason}) -> xóa để tạo lại.")
            p.unlink(missing_ok=True)
            needs_rebuild.append(p)
            continue
        entry = manifest.get(p.name)
        if isinstance(entry, dict):
            expected_size = entry.get("size")
            expected_sha = entry.get("sha256")
            actual_size = p.stat().st_size
            actual_sha = hash_file(p)
            if actual_size != expected_size or actual_sha != expected_sha:
                print(f"[TTS-CACHE] Chunk trung gian lệch digest '{p.name}' -> xóa để tạo lại.")
                p.unlink(missing_ok=True)
                needs_rebuild.append(p)
                continue
    return needs_rebuild


def record_verified_wav_cache(
    paths: Iterable[str | Path],
    manifest_path: str | Path,
) -> Dict[str, Dict[str, Any]]:
    """Xác thực bắt buộc toàn bộ chunk WAV vừa tạo và lưu digest vào manifest nguyên tử (R03)."""
    mpath = Path(manifest_path)
    manifest = _load_wav_manifest(mpath)
    for raw_p in paths:
        p = Path(raw_p)
        validate_media(p, kind="wav", use_ffprobe=False)
        manifest[p.name] = {
            "size": p.stat().st_size,
            "sha256": hash_file(p),
        }
    _save_wav_manifest(mpath, manifest)
    return manifest


class VieNeuEngine:
    """Lớp bọc VieNeu-TTS v3 Turbo hỗ trợ Preset Voice, Zero-Shot Voice Clone và GPU Batch."""

    def __init__(self, batch_size: int = 16, force_cpu: bool = False) -> None:
        from vieneu import Vieneu  # type: ignore

        self.batch_size = batch_size
        self.tts = Vieneu(backend="onnx") if force_cpu else Vieneu()
        self.registered_clones: Dict[str, str] = {}
        print(f"[TTS] Đã khởi tạo VieNeu-TTS v3 Turbo (48kHz) | batch_size={batch_size}")

    def register_voice_clone(self, voice_name: str, ref_audio_path: str | Path) -> str:
        """Đăng ký giọng clone từ file mẫu 3–10 giây (tự đổi .mp3/.m4a sang .wav PCM sạch bằng FFmpeg)."""
        ref_path = Path(ref_audio_path)
        if not ref_path.exists():
            raise FileNotFoundError(f"Không tìm thấy file giọng mẫu để clone: {ref_path}")
        if voice_name not in self.registered_clones:
            usable_ref = ref_path
            if ref_path.suffix.lower() != ".wav":
                cache_dir = ref_path.parent / "_wav_cache"
                cache_dir.mkdir(parents=True, exist_ok=True)
                wav_ref = cache_dir / f"{ref_path.stem}_{hash_file(ref_path)[:10]}.wav"
                if not wav_ref.exists() or wav_ref.stat().st_size < 1000:
                    with staged_output(wav_ref, kind="wav", use_ffprobe=False) as staged_wav:
                        run_ffmpeg(
                            [
                                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                                "-i", str(ref_path), "-vn", "-ar", str(SAMPLE_RATE), "-ac", "1",
                                "-c:a", "pcm_s16le", str(staged_wav),
                            ],
                            "ConvertVoiceSampleToWAV",
                        )
                usable_ref = wav_ref
            self.tts.add_voice(voice_name, str(usable_ref))
            self.registered_clones[voice_name] = str(usable_ref)
            print(f"[TTS] Đã đăng ký giọng clone '{voice_name}' từ {ref_path.name}")
        return voice_name

    def resolve_voice(self, voice_spec: str, voice_samples_dir: Optional[Path] = None) -> Tuple[Optional[str], Optional[str]]:
        """Tìm file giọng ngoài (.wav/.mp3/.m4a/.flac/.ogg) không phân biệt hoa/thường trong voice_samples/ (và assets/); ngược lại dùng preset."""
        if not voice_spec:
            return "Quang Sơn", None
        spec = str(voice_spec).strip()
        audio_exts = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac"}

        p = Path(spec)
        if p.exists() and p.is_file():
            name = f"clone_{p.stem.lower()}"
            self.register_voice_clone(name, p)
            return name, self.registered_clones[name]

        search_dirs: List[Path] = []
        if voice_samples_dir is not None:
            search_dirs.append(Path(voice_samples_dir))
            # Hỗ trợ luôn trường hợp người dùng thả nhầm file giọng vào thư mục assets/ hoặc colab_factory/assets/voice_samples/
            if Path(voice_samples_dir).name == "voice_samples":
                search_dirs.append(Path(voice_samples_dir).parent)
        mod_assets = Path(__file__).resolve().parents[1] / "assets"
        for extra_d in (mod_assets / "voice_samples", mod_assets):
            if extra_d not in search_dirs:
                search_dirs.append(extra_d)

        spec_lower = spec.lower()
        spec_stem_lower = Path(spec).stem.lower()
        for sdir in search_dirs:
            if not sdir.exists():
                continue
            direct = sdir / spec
            if direct.exists() and direct.is_file():
                name = f"clone_{direct.stem.lower()}"
                self.register_voice_clone(name, direct)
                return name, self.registered_clones[name]
            for f in sorted(sdir.iterdir()):
                if not f.is_file() or f.suffix.lower() not in audio_exts:
                    continue
                if f.name.lower() == spec_lower or f.stem.lower() == spec_stem_lower:
                    name = f"clone_{f.stem.lower()}"
                    self.register_voice_clone(name, f)
                    return name, self.registered_clones[name]

        # Nếu người dùng gõ rõ đuôi file âm thanh nhưng không thấy file nào -> báo lỗi rõ đường dẫn thay vì đẩy tên file vào preset!
        if Path(spec).suffix.lower() in audio_exts:
            avail = []
            for sdir in search_dirs:
                if sdir.exists():
                    avail.extend(f"{sdir.name}/{f.name}" for f in sorted(sdir.iterdir()) if f.is_file() and f.suffix.lower() in audio_exts)
            raise FileNotFoundError(
                f"Không tìm thấy file giọng ngoài '{spec}' trong '{voice_samples_dir}'. "
                f"Hãy tải file vào đúng thư mục assets/voice_samples/ (hiện thấy: {avail or 'chưa có file âm thanh nào'})."
            )
        return spec, None

    def synth_batch_to_files(
        self,
        items: List[Tuple[str, Path]],
        voice: str = "Quang Sơn",
        ref_audio: Optional[str] = None,
        skip_existing: bool = True,
    ) -> List[Path]:
        """Tổng hợp danh sách (text, out_wav_path) theo từng lô GPU, lưu checkpoint ngay từng file."""
        import soundfile as sf

        pending: List[Tuple[str, Path]] = []
        for text, out_path in items:
            out_path = Path(out_path)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            if skip_existing and out_path.exists():
                try:
                    validate_media(out_path, kind="wav", use_ffprobe=False)
                    continue
                except MediaValidationError as exc:
                    print(f"[TTS] Phát hiện chunk hỏng '{out_path.name}' ({exc.reason}) -> tổng hợp lại.")
                    out_path.unlink(missing_ok=True)
            cleaned = normalize_vi_text(text)
            if cleaned:
                pending.append((cleaned, out_path))

        if not pending:
            print(f"[TTS] Toàn bộ {len(items)} đoạn đã có sẵn trong checkpoint, bỏ qua render.")
            return [p for _, p in items]

        print(f"[TTS] Đang tổng hợp {len(pending)}/{len(items)} đoạn bằng giọng '{voice}' (batch={self.batch_size})...")
        for start in range(0, len(pending), self.batch_size):
            batch = pending[start : start + self.batch_size]
            texts = [t for t, _ in batch]
            try:
                if hasattr(self.tts, "infer_batch") and len(texts) > 1:
                    if ref_audio and voice not in self.registered_clones:
                        audios = self.tts.infer_batch(
                            texts, ref_audio=ref_audio, denoise=True, batch_size=self.batch_size
                        )
                    else:
                        audios = self.tts.infer_batch(texts, voice=voice, batch_size=self.batch_size)
                elif ref_audio and voice not in self.registered_clones:
                    audios = [self.tts.infer(t, ref_audio=ref_audio, denoise=True) for t in texts]
                else:
                    audios = [self.tts.infer(t, voice=voice) for t in texts]
            except Exception as exc:
                print(f"[TTS] Cảnh báo batch lỗi ({exc}), tự chuyển sang chạy tuần tự an toàn...")
                if ref_audio and voice not in self.registered_clones:
                    audios = [self.tts.infer(t, ref_audio=ref_audio, denoise=True) for t in texts]
                else:
                    audios = [self.tts.infer(t, voice=voice) for t in texts]

            for (_, out_path), audio in zip(batch, audios):
                arr = np.asarray(audio, dtype=np.float32)
                with staged_output(out_path, kind="wav", use_ffprobe=False) as staged_wav:
                    sf.write(str(staged_wav), arr, SAMPLE_RATE, subtype="PCM_16")
            done_cnt = min(start + len(batch), len(pending))
            print(f"  -> Đã lưu checkpoint TTS: {done_cnt}/{len(pending)} đoạn")

        return [p for _, p in items]

    def close(self) -> None:
        try:
            if hasattr(self.tts, "close"):
                self.tts.close()
        except Exception:
            pass
        del self.tts
        free_vram("VieNeu-TTS")


def make_silence_wav(out_path: Path, duration_sec: float, sr: int = SAMPLE_RATE) -> Path:
    out_path = Path(out_path)
    n = max(1, int(round(duration_sec * sr)))
    return write_pcm16_wav_atomic(out_path, b"\x00\x00" * n, sr=sr, channels=1)


def apply_voice_fx(
    in_wav: Path,
    out_wav: Path,
    speed: float = 1.0,
    pitch_semitones: float = 0.0,
    radio_fx: bool = False,
    whisper_fx: bool = False,
    dark_room_fx: bool = False,
) -> Path:
    """Chỉnh tốc độ, cao độ trầm, hiệu ứng radio/ghi âm, thì thầm sát tai (whisper) hoặc không gian phòng tối."""
    in_wav = Path(in_wav)
    out_wav = Path(out_wav)
    if in_wav.suffix.lower() == ".wav":
        validate_media(in_wav, kind="wav", use_ffprobe=False)
    filters: List[str] = []

    if abs(pitch_semitones) > 0.01:
        factor = 2.0 ** (pitch_semitones / 12.0)
        new_rate = int(round(SAMPLE_RATE * factor))
        filters.append(f"asetrate={new_rate},aresample={SAMPLE_RATE}")
        # Bù tốc độ để đổi pitch không làm lệch nhịp nói
        inv_speed = 1.0 / factor
        speed = speed * inv_speed

    if abs(speed - 1.0) > 0.01:
        # Chained atempo nếu ngoài dải [0.5, 2.0]
        s = max(0.5, min(2.0, speed))
        filters.append(f"atempo={s:.4f}")

    if radio_fx:
        filters.append("highpass=f=320,lowpass=f=2900,acompressor=threshold=-20dB:ratio=4,aecho=0.8:0.85:32:0.15,volume=1.1")
    elif whisper_fx:
        filters.append(
            "highpass=f=420,equalizer=f=3200:width_type=q:width=1.2:g=4.5,"
            "acompressor=threshold=-24dB:ratio=4.5:attack=10:release=120,aecho=0.8:0.85:26:0.18,volume=0.92"
        )
    elif dark_room_fx:
        filters.append("lowshelf=g=2.2:f=145,aecho=0.85:0.88:22:0.12")

    if not filters:
        if in_wav != out_wav:
            with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
                run_ffmpeg(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(in_wav), "-ar", str(SAMPLE_RATE), "-ac", "1", str(staged_wav)], "CopyWAV")
        return out_wav

    with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(in_wav),
            "-af", ",".join(filters),
            "-ar", str(SAMPLE_RATE), "-ac", "1",
            str(staged_wav),
        ]
        run_ffmpeg(cmd, "VoiceFX")
    return out_wav


def fit_audio_to_slot(
    in_wav: Path,
    out_wav: Path,
    target_duration: float,
    max_speedup: float = 1.24,
    min_slowdown: float = 0.94,
) -> Tuple[Path, float]:
    """Căn tốc độ câu lồng tiếng Việt khớp khung thời gian gốc mà vẫn tự nhiên (cho Luồng 1 Remake)."""
    in_wav = Path(in_wav)
    validate_media(in_wav, kind="wav", use_ffprobe=False)
    actual = fast_wav_duration(in_wav, strict=True)
    if actual <= 0.05 or target_duration <= 0.1:
        apply_voice_fx(in_wav, out_wav)
        return out_wav, actual

    ratio = actual / target_duration
    if ratio > 1.03:
        speed = min(max_speedup, ratio)
        apply_voice_fx(in_wav, out_wav, speed=speed)
    elif ratio < 0.85:
        speed = max(min_slowdown, ratio)
        apply_voice_fx(in_wav, out_wav, speed=speed)
    else:
        apply_voice_fx(in_wav, out_wav, speed=1.0)

    return out_wav, fast_wav_duration(out_wav, strict=True)


CALIBRATION_TEXT_VI = (
    "Hôm nay trời mưa nhẹ, anh ấy bước nhanh qua con phố nhỏ rồi dừng lại trước cánh cửa cũ kỹ bên kia đường."
)
CALIBRATION_SYLLABLES = len(CALIBRATION_TEXT_VI.split())


def calibrate_voice_rate(
    engine: "VieNeuEngine",
    voice_spec: str,
    samples_dir: Path,
    tmp_dir: Path,
    base_speed: float = 1.0,
    pitch_semitones: float = 0.0,
    overhead_sec: float = 0.16,
) -> Dict[str, Any]:
    """Đo tốc độ đọc tiếng Việt thực tế (âm tiết/giây) của đúng giọng VieNeu đã chọn (~1.5s trên GPU)."""
    tmp_dir = Path(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    raw_cal = tmp_dir / "_voice_cal_raw.wav"
    fx_cal = tmp_dir / "_voice_cal_fx.wav"
    v_name, v_ref = engine.resolve_voice(voice_spec, samples_dir)
    engine.synth_batch_to_files([(CALIBRATION_TEXT_VI, raw_cal)], voice=v_name, ref_audio=v_ref, skip_existing=False)
    apply_voice_fx(raw_cal, fx_cal, speed=float(base_speed), pitch_semitones=float(pitch_semitones))
    dur = fast_wav_duration(fx_cal, strict=True)
    # 1 dấu phẩy (~0.20s) + overhead khởi động (~0.16s)
    net_speech = max(0.8, dur - overhead_sec - 0.20)
    syl_per_sec = max(2.4, min(6.2, CALIBRATION_SYLLABLES / net_speech))
    return {
        "voice": str(voice_spec),
        "base_speed": float(base_speed),
        "pitch_semitones": float(pitch_semitones),
        "sample_syllables": CALIBRATION_SYLLABLES,
        "sample_duration_sec": round(dur, 3),
        "syllables_per_sec": round(syl_per_sec, 2),
        "overhead_sec": float(overhead_sec),
        "calibrated": True,
    }


def plan_smooth_dub_schedule(
    raw_durations: List[float],
    segments: List[Dict[str, Any]],
    src_dur: float,
    *,
    base_speed: float = 1.0,
    max_speedup_ratio: float = 1.10,
    max_step_delta: float = 0.05,
    lead_borrow_sec: float = 0.14,
    syllables_per_sec: float = 3.8,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Lập lịch tốc độ & mốc thời gian lồng tiếng mượt — KHÔNG kéo chậm câu ngắn, KHÔNG nhảy tốc độ đột ngột.

    Nguyên tắc:
    1. Tốc độ nền >= base_speed (câu ngắn giữ nguyên tốc độ tự nhiên thay vì kéo chậm giả tạo).
    2. Trước khi tua nhanh, ưu tiên mượn khoảng im lặng kề trước (tối đa lead_borrow_sec) và khoảng trống tới câu sau.
    3. Giới hạn trần tua chặt (<= base_speed * max_speedup_ratio, mặc định +10%) và làm mượt chênh lệch giữa 2 câu liền kề (<= max_step_delta = 5%).
    4. Trả về danh sách cảnh báo QA cho những câu bị dịch quá dài để người dùng biết chính xác câu nào nên rút gọn.
    """
    n = len(segments)
    if n == 0:
        return [], []

    base_spd = max(0.85, min(1.30, float(base_speed)))
    max_ratio = max(1.02, min(1.35, float(max_speedup_ratio)))
    max_spd = base_spd * max_ratio
    step_delta = max(0.01, float(max_step_delta))

    # Pass 1: Tính tốc độ mong muốn cho từng câu dựa trên khoảng trống đàn hồi thực tế
    desired_speeds: List[float] = []
    elastic_slots: List[float] = []
    for i, seg in enumerate(segments):
        raw_d = max(0.05, float(raw_durations[i]))
        d_at_base = raw_d / base_spd
        s_t = float(seg["start"])
        e_t = float(seg["end"])
        prev_end = float(segments[i - 1]["end"]) if i > 0 else 0.0
        next_start = float(segments[i + 1]["start"]) if (i + 1 < n) else max(src_dur, e_t + 1.0)
        lead_room = min(lead_borrow_sec, max(0.0, s_t - prev_end - 0.06)) if i > 0 else min(lead_borrow_sec, max(0.0, s_t))
        avail = max(e_t - s_t, (next_start - (s_t - lead_room)) - 0.06)
        avail = max(0.45, avail)
        elastic_slots.append(avail)

        if d_at_base <= avail:
            desired_speeds.append(base_spd)
        else:
            needed = raw_d / avail
            desired_speeds.append(min(max_spd, max(base_spd, needed)))

    # Pass 2: Làm mượt tốc độ hai chiều (forward + backward) để 2 câu liền kề KHÔNG BAO GIỜ lệch quá max_step_delta
    smooth_speeds = list(desired_speeds)
    for i in range(1, n):
        if smooth_speeds[i] > smooth_speeds[i - 1] + step_delta:
            smooth_speeds[i] = smooth_speeds[i - 1] + step_delta
    for i in range(n - 2, -1, -1):
        if smooth_speeds[i] > smooth_speeds[i + 1] + step_delta:
            smooth_speeds[i] = smooth_speeds[i + 1] + step_delta
    # Giới hạn không tụt dưới base_spd và không vượt max_spd
    smooth_speeds = [round(max(base_spd, min(max_spd, s)), 4) for s in smooth_speeds]

    # Pass 3: Tính lịch phát không chồng lời + phát hiện câu vượt khung cần báo QA
    plan: List[Dict[str, Any]] = []
    warnings: List[str] = []
    cursor_end = 0.0
    for i, seg in enumerate(segments):
        raw_d = max(0.05, float(raw_durations[i]))
        spd = smooth_speeds[i]
        est_dur = raw_d / spd
        s_t = float(seg["start"])
        # Nếu cần, mượn nhẹ khoảng trống ngay trước mốc gốc (nhưng luôn cách câu trước >= 0.04s)
        earliest = cursor_end + 0.04 if i > 0 else 0.0
        target_start = s_t
        if s_t + est_dur > (float(segments[i + 1]["start"]) - 0.06 if i + 1 < n else max(src_dur, float(seg["end"]) + 0.8)):
            target_start = max(earliest, s_t - lead_borrow_sec)
        start_t = max(earliest, target_start)
        end_t = start_t + est_dur
        cursor_end = end_t

        next_s = float(segments[i + 1]["start"]) if (i + 1 < n) else max(src_dur, float(seg["end"]) + 1.0)
        overflow = end_t - (next_s - 0.04)
        if overflow > 0.35:
            trim_words = max(2, int(round(overflow * max(2.5, syllables_per_sec))))
            seg_id = seg.get("id", i + 1)
            warnings.append(
                f"Câu #{seg_id} (mốc {s_t:.1f}s): dài dư ~{overflow:.2f}s (tốc độ đang khóa mượt {spd:.2f}x) "
                f"-> gợi ý rút gọn ~{trim_words} từ trong translated_vi.srt nếu muốn khớp hình tuyệt đối."
            )

        plan.append({
            "index": i,
            "id": seg.get("id", i + 1),
            "start": round(start_t, 3),
            "est_end": round(end_t, 3),
            "speed": spd,
            "elastic_slot": round(elastic_slots[i], 3),
            "overflow_sec": round(max(0.0, overflow), 3),
        })

    return plan, warnings


def concat_wavs(wav_paths: List[Path], out_wav: Path) -> Path:
    """Nối danh sách file WAV (cùng 48kHz mono) qua staging nguyên tử không suy hao."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for p in wav_paths:
        p = Path(p)
        validate_media(p, kind="wav", use_ffprobe=False)
        escaped = str(p.resolve()).replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
    with attempt_temp_dir(out_wav.parent, prefix="concat_wav") as tmp_dir:
        list_file = tmp_dir / "concat.txt"
        list_file.write_text("\n".join(lines), encoding="utf-8")
        with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le",
                str(staged_wav),
            ]
            run_ffmpeg(cmd, "ConcatWAV")
    return out_wav
