"""Quản lý môi trường Google Colab / Kaggle, Google Drive, VRAM/RAM, FFmpeg và xác thực media."""

from __future__ import annotations

from contextlib import contextmanager
import gc
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import threading
import time
from typing import Any, Dict, Iterator, Optional
import uuid


class FFmpegExecutionError(RuntimeError):
    """Lỗi có ngữ cảnh khi chạy FFmpeg/ffprobe."""

    def __init__(self, step: str, returncode: int, stderr_tail: str, cmd: Optional[list[str]] = None) -> None:
        self.step = step
        self.returncode = returncode
        self.stderr_tail = stderr_tail
        self.cmd = cmd or []
        super().__init__(f"[{step}] Lỗi FFmpeg (code {returncode}):\n{stderr_tail}")


class MediaValidationError(RuntimeError):
    """Lỗi xác thực hợp đồng media trước khi publish hoặc khi resume."""

    def __init__(self, path: str | Path, kind: str, reason: str) -> None:
        self.path = Path(path)
        self.kind = kind
        self.reason = reason
        super().__init__(f"[MEDIA:{kind}] File không hợp lệ '{self.path}': {reason}")


def detect_platform() -> str:
    """Phát hiện môi trường đang chạy: 'colab', 'kaggle', hoặc 'local'."""
    if os.path.exists("/content") and "COLAB_RELEASE_TAG" in os.environ:
        return "colab"
    try:
        import google.colab  # type: ignore  # noqa: F401
        return "colab"
    except Exception:
        pass
    if os.path.exists("/kaggle/working"):
        return "kaggle"
    return "local"


def setup_workspace(
    drive_folder: str = "/content/drive/MyDrive/AI_CONTENT_STUDIO",
    mount_drive: bool = True,
) -> Path:
    """Mount Google Drive (nếu trên Colab) và khởi tạo cây thư mục chuẩn."""
    platform = detect_platform()
    if platform == "colab":
        if mount_drive and not os.path.exists("/content/drive/MyDrive"):
            from google.colab import drive  # type: ignore
            drive.mount("/content/drive")
        root = Path(drive_folder)
    elif platform == "kaggle":
        root = Path("/kaggle/working/AI_CONTENT_STUDIO")
    else:
        root = Path(drive_folder) if os.path.exists(drive_folder) else Path.cwd()

    subdirs = [
        "studio/episodes",
        "assets/fonts",
        "assets/music/horror",
        "assets/music/remake",
        "assets/music/audiobook",
        "assets/ambience",
        "assets/sfx",
        "assets/voice_samples",
        "jobs/01_remake",
        "jobs/02_horror",
        "jobs/03_audiobook",
    ]
    for rel in subdirs:
        (root / rel).mkdir(parents=True, exist_ok=True)

    print(f"[ENV] Platform: {platform} | Workspace root: {root}")
    return root


def record_production_time(checkpoint: Any, step: int, started: float) -> None:
    """Keep completed stage timings for the current NB01 production run."""
    elapsed = round(time.perf_counter() - started, 2)
    prior = checkpoint.get_meta("production_seconds") or {}
    times = {str(i): prior[str(i)] for i in range(1, step) if str(i) in prior}
    times[str(step)] = elapsed
    checkpoint.set_meta("production_seconds", times)
    print(f"⏱️ Bước {step}: {elapsed:.1f} giây tự động.")


def show_production_time(checkpoint: Any) -> None:
    times = checkpoint.get_meta("production_seconds") or {}
    if all(str(i) in times for i in (1, 2, 3)):
        stages = [times[str(i)] for i in (1, 2, 3)]
        details = " + ".join(f"{elapsed:.1f}" for elapsed in stages)
        print(f"⏱️ Tổng tự động Bước 1–3: {sum(stages):.1f}s ({details}s). Chưa tính dịch và rà thủ công.")


def free_vram(label: str = "") -> None:
    """Giải phóng mạnh RAM & VRAM giữa các bước trên Colab Free (12.7GB RAM / 16GB VRAM)."""
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
            alloc_gb = torch.cuda.memory_allocated() / (1024 ** 3)
            resv_gb = torch.cuda.memory_reserved() / (1024 ** 3)
            tag = f" ({label})" if label else ""
            print(f"[MEM] Đã dọn RAM/VRAM{tag} | VRAM đang giữ: {alloc_gb:.2f}GB (reserved {resv_gb:.2f}GB)")
    except Exception:
        pass


def check_hardware() -> Dict[str, object]:
    """In thông tin GPU/RAM/FFmpeg để người dùng biết ngay Colab đang cấp T4 hay CPU."""
    info: Dict[str, object] = {
        "platform": detect_platform(),
        "cuda": False,
        "gpu_name": "CPU only",
        "vram_gb": 0.0,
        "nvenc": False,
        "ffmpeg": shutil.which("ffmpeg") is not None,
    }
    try:
        import torch
        if torch.cuda.is_available():
            info["cuda"] = True
            info["gpu_name"] = torch.cuda.get_device_name(0)
            props = torch.cuda.get_device_properties(0)
            info["vram_gb"] = round(props.total_memory / (1024 ** 3), 2)
    except Exception:
        pass

    info["nvenc"] = detect_nvenc(verbose=bool(info["cuda"]))
    print(
        f"[HW] GPU: {info['gpu_name']} ({info['vram_gb']} GB VRAM) | "
        f"NVENC: {'OK' if info['nvenc'] else 'Fallback libx264'} | "
        f"FFmpeg: {'OK' if info['ffmpeg'] else 'MISSING'}"
    )
    return info


_NVENC_PRESET: Optional[str] = None


def detect_nvenc(verbose: bool = False) -> bool:
    """Kiểm tra FFmpeg có dùng được h264_nvenc trên GPU hiện tại hay không.

    Dùng kích thước 256x256 (bắt buộc >=145px trên kiến trúc Turing như Tesla T4;
    64x64 cũ luôn bị T4 từ chối NV_ENC_ERR_INVALID_PARAM khiến rơi về CPU libx264).
    """
    global _NVENC_PRESET
    if not shutil.which("ffmpeg"):
        return False
    last_err = ""
    for preset in ("p3", "p4", "fast"):
        try:
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1",
                "-c:v", "h264_nvenc", "-preset", preset, "-pix_fmt", "yuv420p",
                "-f", "null", "-",
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
            if res.returncode == 0:
                _NVENC_PRESET = preset
                return True
            err_lines = [ln.strip() for ln in (res.stderr or "").splitlines() if ln.strip()]
            if err_lines:
                last_err = err_lines[-1]
        except Exception as exc:
            last_err = str(exc)
    if verbose and last_err:
        print(f"[HW] ℹ️ Chưa bật được GPU NVENC ({last_err}) -> dùng CPU libx264.")
    return False


def get_video_encoder_args(prefer_nvenc: bool = True, crf: int = 20) -> list[str]:
    """Trả về tham số encoder tối ưu tốc độ trên Colab T4 (tự fallback CPU nếu cần)."""
    if prefer_nvenc and detect_nvenc():
        preset = _NVENC_PRESET or "p4"
        return ["-c:v", "h264_nvenc", "-preset", preset, "-rc", "vbr", "-cq", str(crf), "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def _fmt_mmss(sec: float) -> str:
    s = max(0, int(round(sec)))
    h, rem = divmod(s, 3600)
    m, ss = divmod(rem, 60)
    return f"{h:d}:{m:02d}:{ss:02d}" if h > 0 else f"{m:02d}:{ss:02d}"


def run_ffmpeg_with_progress(
    cmd: list[str],
    total_dur_sec: float,
    desc: str = "FFmpeg",
    interval_sec: float = 8.0,
    timeout_sec: Optional[float] = None,
) -> None:
    """Chạy FFmpeg có in tiến trình %, tốc độ (speed) và thời gian còn lại theo chu kỳ."""
    run_cmd = list(cmd)
    if run_cmd and "-progress" not in run_cmd:
        run_cmd = [run_cmd[0], "-progress", "pipe:1", "-nostats", *run_cmd[1:]]

    proc = subprocess.Popen(
        run_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )
    stderr_lines: list[str] = []

    def _drain_stderr() -> None:
        if proc.stderr is None:
            return
        for line in proc.stderr:
            stderr_lines.append(line.rstrip("\r\n"))

    t_err = threading.Thread(target=_drain_stderr, daemon=True)
    t_err.start()

    start_wall = time.monotonic()
    last_print = start_wall
    cur_sec = 0.0
    saw_us = False
    speed_str = ""
    total_s = max(0.1, float(total_dur_sec or 0.0))

    try:
        if proc.stdout is not None:
            for raw in proc.stdout:
                line = raw.strip()
                if line.startswith("out_time_us="):
                    val = line.split("=", 1)[1].strip()
                    if val.isdigit():
                        cur_sec = int(val) / 1_000_000.0
                        saw_us = True
                elif line.startswith("out_time_ms=") and not saw_us:
                    val = line.split("=", 1)[1].strip()
                    if val.isdigit():
                        cur_sec = int(val) / 1_000_000.0
                elif line.startswith("speed="):
                    speed_str = line.split("=", 1)[1].strip()
                elif line == "progress=continue":
                    now = time.monotonic()
                    if timeout_sec is not None and (now - start_wall) > timeout_sec:
                        proc.kill()
                        raise FFmpegExecutionError(desc, -1, f"Quá thời gian cho phép ({timeout_sec}s)", cmd=run_cmd)
                    if (now - last_print) >= max(1.0, float(interval_sec)):
                        pct = min(99.9, (cur_sec / total_s) * 100.0)
                        eta_txt = ""
                        try:
                            spd_val = float(speed_str.rstrip("x"))
                            if spd_val > 0.01 and cur_sec < total_s:
                                eta_txt = f" | còn ~{_fmt_mmss((total_s - cur_sec) / spd_val)}"
                        except Exception:
                            pass
                        spd_lbl = speed_str if speed_str and speed_str != "N/A" else "..."
                        print(
                            f"[RENDER] ⏳ {desc}: {pct:5.1f}% ({_fmt_mmss(cur_sec)} / {_fmt_mmss(total_s)}) "
                            f"| tốc độ {spd_lbl}{eta_txt}",
                            flush=True,
                        )
                        last_print = now
        ret = proc.wait(timeout=max(5.0, (timeout_sec - (time.monotonic() - start_wall))) if timeout_sec else None)
    except subprocess.TimeoutExpired as exc:
        proc.kill()
        t_err.join(timeout=2.0)
        raise FFmpegExecutionError(desc, -1, f"Quá thời gian cho phép ({timeout_sec}s)", cmd=run_cmd) from exc
    finally:
        t_err.join(timeout=5.0)

    if ret != 0:
        tail = "\n".join(stderr_lines[-30:])
        raise FFmpegExecutionError(desc, ret, tail, cmd=run_cmd)


def run_ffmpeg(cmd: list[str], desc: str = "FFmpeg", timeout_sec: Optional[float] = None) -> None:
    """Chạy FFmpeg an toàn và ném lỗi có ngữ cảnh rõ ràng nếu thất bại."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired as exc:
        raise FFmpegExecutionError(desc, -1, f"Quá thời gian cho phép ({timeout_sec}s)", cmd=cmd) from exc
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.splitlines()[-30:])
        raise FFmpegExecutionError(desc, proc.returncode, tail, cmd=cmd)


def probe_media(media_path: str | Path, strict: bool = True) -> Dict[str, Any]:
    """Đọc metadata stream/format chuẩn JSON bằng ffprobe; chế độ strict ném MediaValidationError nếu lỗi."""
    p = Path(media_path)
    if not p.exists() or p.stat().st_size == 0:
        if strict:
            raise MediaValidationError(p, "media", "File không tồn tại hoặc 0 byte")
        return {}
    cmd = [
        "ffprobe", "-v", "error",
        "-show_streams", "-show_format", "-of", "json",
        str(p),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0 or not res.stdout.strip():
        if strict:
            raise MediaValidationError(p, "media", res.stderr.strip() or f"ffprobe exit {res.returncode}")
        return {}
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        if strict:
            raise MediaValidationError(p, "media", f"JSON ffprobe không hợp lệ: {exc}") from exc
        return {}
    streams = data.get("streams") or []
    fmt = data.get("format") or {}
    if strict and not streams:
        raise MediaValidationError(p, "media", "Không tìm thấy stream media nào")
    dur = 0.0
    try:
        dur = float(fmt.get("duration") or 0.0)
    except (TypeError, ValueError):
        dur = 0.0
    if dur <= 0.0:
        for st in streams:
            try:
                sd = float(st.get("duration") or 0.0)
                if sd > dur:
                    dur = sd
            except (TypeError, ValueError):
                pass
    data["duration"] = dur
    return data


def _infer_media_kind(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".wav":
        return "wav"
    if ext in {".mp4", ".mkv", ".mov", ".m4v", ".webm"}:
        return "mp4"
    if ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        return "image"
    if ext == ".json":
        return "json"
    if ext in {".mp3", ".m4a", ".aac", ".ogg", ".flac"}:
        return "audio"
    return "file"


def _validate_wav_stream(f, file_size: int, path: Path) -> Optional[Dict[str, Any]]:
    """Kiểm tra RIFF/fmt/data/byte cuối trên stream đang mở; trả None nếu là biến thể RF64/nén cần soundfile."""
    if file_size < 44:
        raise MediaValidationError(path, "wav", f"Kích thước quá nhỏ ({file_size} bytes)")
    f.seek(0)
    header = f.read(12)
    if len(header) < 12 or header[:4] not in (b"RIFF", b"RF64") or header[8:12] != b"WAVE":
        raise MediaValidationError(path, "wav", "Thiếu header RIFF/WAVE hợp lệ")
    if header[:4] == b"RF64":
        return None

    riff_size = struct.unpack("<I", header[4:8])[0]
    expected_total = riff_size + 8
    if file_size < expected_total:
        raise MediaValidationError(
            path, "wav", f"WAV bị cắt đuôi (thực tế {file_size}B < khai báo RIFF {expected_total}B)"
        )

    audio_fmt: Optional[int] = None
    channels = 0
    sr = 0
    block_align = 0
    data_start = -1
    data_size = 0

    pos = 12
    while pos + 8 <= file_size:
        f.seek(pos)
        ch_hdr = f.read(8)
        if len(ch_hdr) < 8:
            break
        ch_id = ch_hdr[:4]
        ch_size = struct.unpack("<I", ch_hdr[4:8])[0]
        payload_start = pos + 8
        if ch_id == b"fmt ":
            if ch_size < 16 or payload_start + 16 > file_size:
                raise MediaValidationError(path, "wav", f"Chunk fmt không hợp lệ ({ch_size}B)")
            fmt_bytes = f.read(16)
            audio_fmt, channels, sr, _byte_rate, block_align, _bits = struct.unpack("<HHIIHH", fmt_bytes)
        elif ch_id == b"data":
            if payload_start + ch_size > file_size:
                raise MediaValidationError(
                    path, "wav", f"Chunk data WAV bị cắt đuôi (cần {payload_start + ch_size}B, chỉ có {file_size}B)"
                )
            data_start = payload_start
            data_size = ch_size
            if audio_fmt is not None:
                break
        step = 8 + ch_size + (ch_size & 1)
        if step <= 8:
            break
        pos += step

    if data_start < 0:
        raise MediaValidationError(path, "wav", "Không tìm thấy chunk data trong WAV")
    if audio_fmt is None:
        raise MediaValidationError(path, "wav", "Không tìm thấy chunk fmt trong WAV")
    if audio_fmt not in (1, 3):
        return None

    if channels <= 0 or sr <= 0 or block_align <= 0:
        raise MediaValidationError(
            path, "wav", f"Tham số fmt không hợp lệ (ch={channels}, sr={sr}, align={block_align})"
        )
    if data_size < block_align or (data_size % block_align) != 0:
        raise MediaValidationError(
            path, "wav", f"Kích thước chunk data ({data_size}B) không khớp block_align={block_align}"
        )
    frames = data_size // block_align
    if frames <= 0:
        raise MediaValidationError(path, "wav", f"frames={frames}, samplerate={sr}")
    tail_bytes = min(data_size, 1024 * block_align)
    f.seek(data_start + data_size - tail_bytes)
    tail = f.read(tail_bytes)
    if len(tail) < tail_bytes:
        raise MediaValidationError(path, "wav", f"Không đọc đủ byte cuối WAV ({len(tail)}/{tail_bytes})")
    return {
        "kind": "wav",
        "duration": frames / float(sr),
        "frames": frames,
        "samplerate": sr,
        "channels": channels,
    }


def _validate_wav_structure(path: Path) -> Dict[str, Any]:
    """Kiểm tra chặt WAV gồm RIFF/fmt/data chunk size so với kích thước thật + đọc byte PCM cuối (0 ffprobe)."""
    file_size = path.stat().st_size
    with open(path, "rb") as f:
        info = _validate_wav_stream(f, file_size, path)
    if info is not None:
        return info

    import soundfile as sf

    try:
        with sf.SoundFile(str(path)) as sf_obj:
            frames = int(sf_obj.frames)
            sr = int(sf_obj.samplerate)
            channels = int(sf_obj.channels)
            if frames <= 0 or sr <= 0:
                raise MediaValidationError(path, "wav", f"frames={frames}, samplerate={sr}")
            tail_n = min(frames, 1024)
            sf_obj.seek(frames - tail_n)
            tail = sf_obj.read(tail_n, dtype="float32")
            if len(tail) < tail_n:
                raise MediaValidationError(path, "wav", f"Không đọc đủ mẫu cuối WAV ({len(tail)}/{tail_n})")
    except MediaValidationError:
        raise
    except Exception as exc:
        raise MediaValidationError(path, "wav", f"soundfile không đọc được: {exc}") from exc
    return {"kind": "wav", "duration": frames / float(sr), "frames": frames, "samplerate": sr, "channels": channels}


def write_pcm16_wav_atomic(
    final_path: str | Path,
    pcm_bytes: bytes,
    sr: int = 48000,
    channels: int = 1,
) -> Path:
    """Ghi WAV PCM_16 vào file staging theo attempt, xác thực RIFF/fmt/data/tail ngay trên handle rồi os.replace."""
    target = Path(final_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data_size = len(pcm_bytes)
    block_align = channels * 2
    if data_size < block_align or (data_size % block_align) != 0 or data_size + 36 > 0xFFFFFFFF:
        raise MediaValidationError(target, "wav", f"Dữ liệu PCM_16 không hợp lệ ({data_size}B)")
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + data_size,
        b"WAVE",
        b"fmt ",
        16,
        1,
        channels,
        sr,
        sr * block_align,
        block_align,
        16,
        b"data",
        data_size,
    )
    attempt_id = f"{os.getpid()}_{uuid.uuid4().hex[:8]}"
    staging = target.parent / f".staging_{target.stem}_{attempt_id}{target.suffix}"
    try:
        with open(staging, "w+b") as fh:
            fh.write(header)
            fh.write(pcm_bytes)
            fh.flush()
            fh.seek(0, os.SEEK_END)
            written_size = fh.tell()
            info = _validate_wav_stream(fh, written_size, staging)
            if info is None:
                raise MediaValidationError(staging, "wav", "Xác thực WAV PCM_16 thất bại")
        os.replace(staging, target)
    except BaseException:
        staging.unlink(missing_ok=True)
        raise
    finally:
        if staging.exists():
            staging.unlink(missing_ok=True)
    return target


def _validate_mp4_boxes(path: Path) -> None:
    """Duyệt các top-level box ISO-BMFF (ftyp/moov/mdat) để bắt ngay MP4 bị cắt đuôi (<1 ms)."""
    size = path.stat().st_size
    if size < 16:
        raise MediaValidationError(path, "mp4", f"Kích thước quá nhỏ ({size} bytes)")
    with open(path, "rb") as f:
        head = f.read(8)
        if len(head) < 8:
            raise MediaValidationError(path, "mp4", "Thiếu header box MP4")
        is_isobmff = head[4:8] == b"ftyp"
        if not is_isobmff:
            if path.suffix.lower() in {".mp4", ".mov", ".m4v", ".m4a"}:
                raise MediaValidationError(path, "mp4", "Thiếu box 'ftyp' ISO-BMFF hợp lệ")
            return
        pos = 0
        seen: set[bytes] = set()
        while pos < size:
            if size - pos < 8:
                raise MediaValidationError(
                    path, "mp4", f"Header box ISO-BMFF bị cắt tại byte {pos}/{size}"
                )
            f.seek(pos)
            hdr = f.read(8)
            box_size, box_type = struct.unpack(">I4s", hdr)
            hdr_len = 8
            if box_size == 1:
                if size - pos < 16:
                    raise MediaValidationError(
                        path, "mp4", f"Header box 64-bit bị cắt tại byte {pos}/{size}"
                    )
                box_size = struct.unpack(">Q", f.read(8))[0]
                hdr_len = 16
            elif box_size == 0:
                box_size = size - pos
            if box_size < hdr_len:
                raise MediaValidationError(
                    path, "mp4", f"Kích thước box {box_type!r} không hợp lệ ({box_size}B) tại {pos}"
                )
            if pos + box_size > size:
                raise MediaValidationError(
                    path,
                    "mp4",
                    f"Box {box_type!r} vượt quá EOF ({pos + box_size}B > {size}B) — file MP4 bị cắt đuôi",
                )
            seen.add(box_type)
            pos += box_size
    if b"moov" not in seen or b"mdat" not in seen:
        raise MediaValidationError(
            path,
            "mp4",
            f"Thiếu box bắt buộc moov/mdat (hiện có: {sorted(b.decode('latin1') for b in seen)})",
        )


def _run_mp4_ffmpeg_check(path: Path, args: list[str], label: str) -> None:
    """Chạy kiểm tra demux/decode FFmpeg chặt với -v error -xerror cho MP4."""
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-xerror", *args, "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0 or proc.stderr.strip():
        tail = "\n".join(proc.stderr.splitlines()[-15:])
        raise MediaValidationError(path, "mp4", f"{label} lỗi (code {proc.returncode}): {tail}")


def fast_wav_duration(media_path: str | Path, strict: bool = True) -> float:
    """Đo thời lượng thực (giây) của file WAV trực tiếp bằng cấu trúc RIFF + soundfile (0 lần gọi ffprobe)."""
    p = Path(media_path)
    if strict:
        return float(_validate_wav_structure(p)["duration"])
    try:
        return float(_validate_wav_structure(p)["duration"])
    except Exception:
        return 0.0


def validate_media(
    media_path: str | Path,
    kind: str = "auto",
    expect_video: bool = True,
    expect_audio: bool = True,
    full_decode: bool = False,
    use_ffprobe: bool = False,
) -> Dict[str, Any]:
    """Xác thực hợp đồng media theo định dạng (WAV/MP4/Image/JSON/File) tại ranh giới publish hoặc resume."""
    p = Path(media_path)
    resolved_kind = _infer_media_kind(p) if kind == "auto" else kind
    if not p.exists():
        raise MediaValidationError(p, resolved_kind, "File không tồn tại")
    size = p.stat().st_size
    if size == 0:
        raise MediaValidationError(p, resolved_kind, "File 0 byte")

    if resolved_kind == "wav":
        info = _validate_wav_structure(p)
        if use_ffprobe:
            probe = probe_media(p, strict=True)
            audio_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "audio"]
            if not audio_streams:
                raise MediaValidationError(p, "wav", "ffprobe không thấy audio stream")
        return info

    if resolved_kind == "audio":
        probe = probe_media(p, strict=True)
        audio_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "audio"]
        if not audio_streams or probe["duration"] <= 0:
            raise MediaValidationError(p, "audio", "Thiếu audio stream hợp lệ hoặc duration <= 0")
        return {"kind": "audio", "duration": probe["duration"], "streams": probe["streams"]}

    if resolved_kind == "image":
        from PIL import Image

        try:
            with Image.open(p) as img:
                img.load()
                w, h = img.size
                if w <= 0 or h <= 0:
                    raise MediaValidationError(p, "image", f"Kích thước ảnh không hợp lệ: {w}x{h}")
                return {"kind": "image", "width": w, "height": h, "format": img.format}
        except MediaValidationError:
            raise
        except Exception as exc:
            raise MediaValidationError(p, "image", f"Không decode được ảnh: {exc}") from exc

    if resolved_kind == "mp4":
        _validate_mp4_boxes(p)
        probe = probe_media(p, strict=True)
        streams = probe.get("streams", [])
        v_streams = [s for s in streams if s.get("codec_type") == "video"]
        a_streams = [s for s in streams if s.get("codec_type") == "audio"]
        if expect_video and not v_streams:
            raise MediaValidationError(p, "mp4", "Thiếu video stream bắt buộc")
        if expect_audio and not a_streams:
            raise MediaValidationError(p, "mp4", "Thiếu audio stream bắt buộc")
        if probe["duration"] <= 0:
            raise MediaValidationError(p, "mp4", f"Duration không hợp lệ: {probe['duration']}")
        if expect_video:
            w = int(v_streams[0].get("width") or 0)
            h = int(v_streams[0].get("height") or 0)
            if w <= 0 or h <= 0:
                raise MediaValidationError(p, "mp4", f"Kích thước video stream không hợp lệ: {w}x{h}")
        if full_decode or probe["duration"] <= 30.0:
            _run_mp4_ffmpeg_check(p, ["-i", str(p)], "Full decode")
        else:
            _run_mp4_ffmpeg_check(p, ["-i", str(p), "-c", "copy"], "Demux packet check")
            _run_mp4_ffmpeg_check(p, ["-sseof", "-5", "-i", str(p)], "Tail decode (-5s)")
        return {
            "kind": "mp4",
            "duration": probe["duration"],
            "video_streams": len(v_streams),
            "audio_streams": len(a_streams),
            "streams": streams,
        }

    if resolved_kind == "json":
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except Exception as exc:
            raise MediaValidationError(p, "json", f"JSON không hợp lệ: {exc}") from exc
        return {"kind": "json", "size": size}

    return {"kind": "file", "size": size}


@contextmanager
def staged_output(
    final_path: str | Path,
    kind: str = "auto",
    expect_video: bool = True,
    expect_audio: bool = True,
    full_decode: bool = False,
    use_ffprobe: bool = False,
) -> Iterator[Path]:
    """Ghi ra file staging cùng thư mục, cùng suffix, tên riêng theo attempt; kiểm media đạt mới os.replace."""
    target = Path(final_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    attempt_id = f"{os.getpid()}_{uuid.uuid4().hex[:8]}"
    staging = target.parent / f".staging_{target.stem}_{attempt_id}{target.suffix}"
    try:
        yield staging
        validate_media(
            staging,
            kind=kind,
            expect_video=expect_video,
            expect_audio=expect_audio,
            full_decode=full_decode,
            use_ffprobe=use_ffprobe,
        )
        os.replace(staging, target)
    except BaseException:
        staging.unlink(missing_ok=True)
        raise
    finally:
        if staging.exists():
            staging.unlink(missing_ok=True)


@contextmanager
def attempt_temp_dir(parent_dir: str | Path, prefix: str = "attempt") -> Iterator[Path]:
    """Tạo thư mục tạm riêng biệt cho từng attempt (không đụng tên cố định) và tự dọn sạch khi kết thúc."""
    parent = Path(parent_dir)
    parent.mkdir(parents=True, exist_ok=True)
    tmp = parent / f".tmp_{prefix}_{os.getpid()}_{uuid.uuid4().hex[:8]}"
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        yield tmp
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def probe_duration(media_path: str | Path, strict: bool = False) -> float:
    """Đo thời lượng thực (giây) của file audio/video (WAV dùng soundfile 0-ffprobe; định dạng khác dùng ffprobe)."""
    p = Path(media_path)
    if p.suffix.lower() == ".wav":
        return fast_wav_duration(p, strict=strict)
    if strict:
        return float(probe_media(p, strict=True)["duration"])
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(p),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0 or not res.stdout.strip():
        return 0.0
    try:
        return float(res.stdout.strip())
    except ValueError:
        return 0.0


def load_yaml_config(config_path: str | Path) -> dict:
    """Đọc file presets.yaml."""
    import yaml
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def find_font(root: Path, bold: bool = True, preferred_name: str = "") -> Optional[Path]:
    """Tìm font tiếng Việt (ưu tiên font thương hiệu chỉ định, fallback về BeVietnamPro hoặc hệ thống Linux)."""
    module_fonts = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    candidates: list[Path] = []
    if preferred_name:
        clean_name = preferred_name.strip()
        if clean_name:
            candidates.extend([
                root / "assets/fonts" / clean_name,
                root / "colab_factory/assets/fonts" / clean_name,
                module_fonts / clean_name,
            ])
    if bold:
        candidates.extend([
            root / "assets/fonts/BeVietnamPro-Bold.ttf",
            root / "colab_factory/assets/fonts/BeVietnamPro-Bold.ttf",
            module_fonts / "BeVietnamPro-Bold.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ])
    else:
        candidates.extend([
            root / "assets/fonts/BeVietnamPro-Regular.ttf",
            root / "colab_factory/assets/fonts/BeVietnamPro-Regular.ttf",
            module_fonts / "BeVietnamPro-Regular.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ])
    for p in candidates:
        if p.exists():
            return p
    return None


def get_channel_brand(root: Path, channel_key: str) -> Dict[str, Any]:
    """Đọc cấu hình tên kênh & font chữ xuyên suốt từ config/presets.yaml cho từng luồng (horror/remake/audiobook)."""
    defaults: Dict[str, Dict[str, Any]] = {
        "horror": {
            "name": "ĐÊM LẠNH",
            "font": "PlayfairDisplay-Bold.ttf",
            "position": "top_right",
            "opacity": 0.72,
        },
        "remake": {
            "name": "PHIM GỌN",
            "font": "BeVietnamPro-Bold.ttf",
            "position": "top_right",
            "opacity": 0.68,
        },
        "audiobook": {
            "name": "TRẠM ĐÊM",
            "font": "Lora-Bold.ttf",
            "position": "top_right",
            "opacity": 0.72,
        },
    }
    base = dict(defaults.get(channel_key, defaults["horror"]))
    cfg_candidates = [
        root / "colab_factory/config/presets.yaml",
        root / "config/presets.yaml",
        Path(__file__).resolve().parents[1] / "config/presets.yaml",
    ]
    for cfg_p in cfg_candidates:
        if cfg_p.exists():
            try:
                data = load_yaml_config(cfg_p)
                ch = (data.get("channels") or {}).get(channel_key)
                if isinstance(ch, dict):
                    base.update({k: v for k, v in ch.items() if v is not None})
                break
            except Exception:
                pass
    return base
