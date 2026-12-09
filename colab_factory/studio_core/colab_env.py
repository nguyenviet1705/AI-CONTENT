"""Quản lý môi trường Google Colab / Kaggle, Google Drive, VRAM/RAM và FFmpeg NVENC."""

from __future__ import annotations

import gc
import os
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Optional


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

    info["nvenc"] = detect_nvenc()
    print(
        f"[HW] GPU: {info['gpu_name']} ({info['vram_gb']} GB VRAM) | "
        f"NVENC: {'OK' if info['nvenc'] else 'Fallback libx264'} | "
        f"FFmpeg: {'OK' if info['ffmpeg'] else 'MISSING'}"
    )
    return info


def detect_nvenc() -> bool:
    """Kiểm tra FFmpeg có dùng được h264_nvenc trên GPU hiện tại hay không."""
    if not shutil.which("ffmpeg"):
        return False
    try:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.1",
            "-c:v", "h264_nvenc", "-f", "null", "-",
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=15)
        return res.returncode == 0
    except Exception:
        return False


def get_video_encoder_args(prefer_nvenc: bool = True, crf: int = 20) -> list[str]:
    """Trả về tham số encoder tối ưu tốc độ trên Colab T4 (tự fallback CPU nếu cần)."""
    if prefer_nvenc and detect_nvenc():
        return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", str(crf), "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def run_ffmpeg(cmd: list[str], desc: str = "FFmpeg") -> None:
    """Chạy FFmpeg an toàn và in lỗi rõ ràng nếu thất bại."""
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.splitlines()[-25:])
        raise RuntimeError(f"[{desc}] Lỗi FFmpeg (code {proc.returncode}):\n{tail}")


def probe_duration(media_path: str | Path) -> float:
    """Đo thời lượng thực (giây) của file audio/video bằng ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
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


def find_font(root: Path, bold: bool = True) -> Optional[Path]:
    """Tìm font BeVietnamPro có sẵn trong assets/fonts hoặc fallback hệ thống Linux."""
    candidates = (
        [
            root / "assets/fonts/BeVietnamPro-Bold.ttf",
            root / "colab_factory/assets/fonts/BeVietnamPro-Bold.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ]
        if bold
        else [
            root / "assets/fonts/BeVietnamPro-Regular.ttf",
            root / "colab_factory/assets/fonts/BeVietnamPro-Regular.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
    )
    for p in candidates:
        if p.exists():
            return p
    return None
