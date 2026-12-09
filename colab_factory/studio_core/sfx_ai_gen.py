"""Sinh hiệu ứng âm thanh (SFX) riêng cho từng kịch bản bằng AI AudioLDM (0đ trên Colab Free T4).

Dùng chính thư viện `diffusers` đã cài sẵn ở Bước 0 — không cần cài thêm gói hay API key trả phí.
Mọi SFX được lưu vĩnh viễn vào `jobs/02_horror/<MA_TAP>/sfx/<ten>.wav` (chuẩn 48 kHz mono PCM_16,
staging nguyên tử) nên chỉ sinh 1 lần duy nhất cho mỗi tiếng mới.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from .audio_mixer import resolve_sfx_file
from .colab_env import free_vram, staged_output

AUDIOLDM_REPO = "cvssp/audioldm-s-full-v2"
AUDIOLDM_SR = 16000
TARGET_SR = 48000


def _resample_to_48k(audio_16k: np.ndarray, src_sr: int = AUDIOLDM_SR, dst_sr: int = TARGET_SR) -> np.ndarray:
    arr = np.asarray(audio_16k, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=-1)
    if src_sr == dst_sr or arr.size == 0:
        return arr
    from scipy.signal import resample_poly
    import math

    g = math.gcd(int(src_sr), int(dst_sr))
    up = int(dst_sr) // g
    down = int(src_sr) // g
    out = resample_poly(arr, up, down).astype(np.float32)
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > 0.92:
        out = out * (0.90 / peak)
    return out


class AudioLDMSFXGenerator:
    """Bộ sinh SFX từ mô tả tiếng Anh bằng cvssp/audioldm-s-full-v2 (FP16 ~1.5GB VRAM trên Colab T4)."""

    def __init__(self, repo_id: str = AUDIOLDM_REPO) -> None:
        import torch
        from diffusers import AudioLDMPipeline  # type: ignore

        free_vram("Pre-AudioLDM")
        print(f"[SFX-AI] Đang nạp mô hình sinh SFX miễn phí ({repo_id}, FP16)...")
        self.pipe = AudioLDMPipeline.from_pretrained(
            repo_id,
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
        ).to("cuda")
        print("[SFX-AI] ✓ AudioLDM sẵn sàng!")

    def generate(
        self,
        prompt: str,
        out_wav: Path,
        duration_sec: float = 3.5,
        steps: int = 25,
        seed: int = 2026,
    ) -> Path:
        import soundfile as sf
        import torch

        out_wav = Path(out_wav)
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        gen = torch.Generator(device="cuda").manual_seed(int(seed))
        raw = self.pipe(
            prompt=prompt.strip(),
            negative_prompt="music, singing, speech, low quality, harsh clipping",
            num_inference_steps=int(steps),
            audio_length_in_s=max(1.5, min(6.0, float(duration_sec))),
            generator=gen,
        ).audios[0]
        wav_48k = _resample_to_48k(raw, src_sr=AUDIOLDM_SR, dst_sr=TARGET_SR)
        # Fade-in/out nhẹ tránh tiếng 'tách' ở đầu/cuối clip SFX
        fade_n = min(len(wav_48k) // 10, int(TARGET_SR * 0.03))
        if fade_n > 1:
            ramp = np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
            wav_48k[:fade_n] *= ramp
            wav_48k[-fade_n:] *= ramp[::-1]
        with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
            sf.write(str(staged_wav), np.clip(wav_48k, -0.95, 0.95), TARGET_SR, subtype="PCM_16")
        print(f"[SFX-AI] ✓ Đã tạo SFX riêng '{out_wav.name}' từ mô tả: {prompt[:75]}")
        return out_wav

    def close(self) -> None:
        if hasattr(self, "pipe"):
            del self.pipe
        free_vram("AudioLDM")


def ensure_episode_sfx_with_ai(
    sfx_events: List[Dict[str, Any]],
    episode_sfx_dir: Path,
    shared_sfx_dir: Path,
    enable_ai: bool = True,
    has_cuda: bool = False,
) -> List[Path]:
    """Tự động sinh các SFX còn thiếu (có trong kịch bản nhưng chưa có file) vào thư mục sfx/ riêng của tập."""
    episode_sfx_dir = Path(episode_sfx_dir)
    shared_sfx_dir = Path(shared_sfx_dir)
    search_dirs = [episode_sfx_dir, shared_sfx_dir]

    missing: Dict[str, str] = {}
    for ev in sfx_events:
        name = str(ev.get("sfx_name", "")).strip()
        if not name or name in missing:
            continue
        if resolve_sfx_file(name, search_dirs) is not None:
            continue
        prompt = str(ev.get("sfx_prompt", "")).strip()
        if not prompt:
            # Nếu không ghi mô tả sau dấu |, chuyển tên thẻ thành mô tả cơ bản
            prompt = f"realistic horror sound effect of {name.replace('_', ' ')} in a quiet dark room"
        missing[name] = prompt

    if not missing:
        return []

    if not enable_ai or not has_cuda:
        names_str = ", ".join(sorted(missing.keys()))
        print(
            f"[SFX-AI] Có {len(missing)} SFX chưa có file ({names_str}). "
            f"Cần bật GPU T4 + AUTO_GEN_MISSING_SFX_AI=True để AI tự tạo, hoặc tự thả file .wav vào {episode_sfx_dir}."
        )
        return []

    episode_sfx_dir.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []
    gen: Optional[AudioLDMSFXGenerator] = None
    try:
        gen = AudioLDMSFXGenerator()
        for idx, (name, prompt) in enumerate(missing.items()):
            out_p = episode_sfx_dir / f"{name}.wav"
            gen.generate(prompt=prompt, out_wav=out_p, duration_sec=3.5, seed=2026 + idx * 31)
            created.append(out_p)
    except Exception as exc:
        print(f"[SFX-AI] Cảnh báo không thể sinh SFX bằng AI ({exc}); sẽ tiếp tục trộn với các SFX hiện có.")
    finally:
        if gen is not None:
            gen.close()
    return created
