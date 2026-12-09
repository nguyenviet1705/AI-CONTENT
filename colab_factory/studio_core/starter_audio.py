"""Bộ sinh kho nhạc nền, ambience và SFX 100% sạch bản quyền (tự tổng hợp bằng NumPy/SciPy).

Mục đích: Giúp người dùng chưa có kho nhạc nền vẫn chạy được ngay cả 3 luồng Colab từ Ngày 1.
Chỉ tạo những file chưa tồn tại — tuyệt đối không ghi đè nhạc thật tải từ YouTube Audio Library / Pixabay.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict
import numpy as np


def _save_wav(path: Path, data: np.ndarray, sr: int = 48000) -> None:
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak > 0.95:
        data = data * (0.92 / peak)
    sf.write(str(path), data.astype(np.float32), sr, subtype="PCM_16")


def _crossfade_loop(signal: np.ndarray, fade_samples: int) -> np.ndarray:
    """Làm mượt điểm nối đầu-cuối để lặp vòng không nghe tiếng 'tách'."""
    if len(signal) <= fade_samples * 2:
        return signal
    fade = np.linspace(0.0, 1.0, fade_samples, dtype=np.float32)
    body = signal[:-fade_samples].copy()
    tail = signal[-fade_samples:]
    body[:fade_samples] = body[:fade_samples] * fade + tail * (1.0 - fade)
    return body


def _make_pink_noise(n: int, rng: np.random.Generator) -> np.ndarray:
    white = rng.standard_normal(n).astype(np.float32)
    fft = np.fft.rfft(white)
    freqs = np.fft.rfftfreq(n)
    scale = np.where(freqs > 0, 1.0 / np.sqrt(np.maximum(freqs, 1e-6)), 0.0)
    pink = np.fft.irfft(fft * scale, n=n).astype(np.float32)
    pink /= np.max(np.abs(pink)) + 1e-7
    return pink


def _butter_filter(x: np.ndarray, sr: int, cutoff, btype: str = "low", order: int = 3) -> np.ndarray:
    from scipy.signal import butter, filtfilt

    nyq = sr * 0.5
    if isinstance(cutoff, (list, tuple)):
        wn = [max(1.0, c) / nyq for c in cutoff]
    else:
        wn = max(1.0, float(cutoff)) / nyq
    b, a = butter(order, wn, btype=btype)
    return filtfilt(b, a, x).astype(np.float32)


def _synth_dark_drone(sr: int = 48000, duration: float = 60.0) -> np.ndarray:
    rng = np.random.default_rng(101)
    t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
    lfo1 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t)
    lfo2 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.083 * t + 1.2)
    sub = 0.45 * np.sin(2 * np.pi * 55.0 * t)
    fifth = 0.25 * np.sin(2 * np.pi * 82.41 * t + 0.4 * np.sin(2 * np.pi * 0.07 * t))
    eerie = 0.14 * lfo1 * np.sin(2 * np.pi * 116.54 * t)  # tritone nhẹ tạo rợn
    air = 0.12 * lfo2 * _butter_filter(_make_pink_noise(len(t), rng), sr, [120, 650], "band", 2)
    mix = sub + fifth + eerie + air
    mix = _butter_filter(mix, sr, 900.0, "low", 2)
    return _crossfade_loop(mix * 0.55, int(sr * 2.5))


def _synth_warm_pad(sr: int = 48000, duration: float = 60.0, base_freqs=(130.81, 164.81, 196.0, 246.94)) -> np.ndarray:
    t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
    mix = np.zeros_like(t)
    for i, f in enumerate(base_freqs):
        lfo = 0.65 + 0.35 * np.sin(2 * np.pi * (0.04 + i * 0.015) * t + i)
        mix += (0.28 / len(base_freqs)) * lfo * (
            np.sin(2 * np.pi * f * t) + 0.2 * np.sin(2 * np.pi * (f * 2.002) * t)
        )
    mix = _butter_filter(mix, sr, 1200.0, "low", 2)
    return _crossfade_loop(mix * 0.65, int(sr * 3.0))


def _synth_rain(sr: int = 48000, duration: float = 45.0) -> np.ndarray:
    rng = np.random.default_rng(202)
    n = int(sr * duration)
    pink = _make_pink_noise(n, rng)
    rain_bed = _butter_filter(pink, sr, [350, 5200], "band", 2) * 0.45
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)
    swell = 0.85 + 0.15 * np.sin(2 * np.pi * 0.09 * t)
    return _crossfade_loop(rain_bed * swell, int(sr * 2.0))


def _synth_fluorescent_hum(sr: int = 48000, duration: float = 30.0) -> np.ndarray:
    rng = np.random.default_rng(303)
    t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
    hum = 0.25 * np.sin(2 * np.pi * 50.0 * t) + 0.35 * np.sin(2 * np.pi * 100.0 * t) + 0.12 * np.sin(2 * np.pi * 200.0 * t)
    buzz = 0.08 * _butter_filter(_make_pink_noise(len(t), rng), sr, [1000, 3800], "band", 2)
    flicker = 1.0 - 0.22 * (np.sin(2 * np.pi * 0.37 * t) > 0.96).astype(np.float32)
    return _crossfade_loop((hum + buzz) * flicker * 0.45, int(sr * 1.5))


def _synth_night_wind(sr: int = 48000, duration: float = 45.0) -> np.ndarray:
    rng = np.random.default_rng(404)
    n = int(sr * duration)
    pink = _make_pink_noise(n, rng)
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)
    low = _butter_filter(pink, sr, [90, 420], "band", 2)
    mid = _butter_filter(pink, sr, [300, 950], "band", 2)
    gust = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.067 * t)) ** 2
    return _crossfade_loop((low * 0.6 + mid * 0.35 * gust) * 0.55, int(sr * 2.5))


def _synth_door_knock(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(505)
    total = np.zeros(int(sr * 2.2), dtype=np.float32)
    for idx, start_s in enumerate([0.1, 0.62, 1.15]):
        dur = 0.24
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-t * 24.0)
        wood = (
            0.7 * np.sin(2 * np.pi * 135.0 * t * np.exp(-t * 2.2))
            + 0.35 * np.sin(2 * np.pi * 285.0 * t)
            + 0.25 * _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, [200, 1200], "band", 2)
        ) * env * (0.9 + 0.1 * idx)
        s = int(start_s * sr)
        total[s : s + len(wood)] += wood
    return total * 0.85


def _synth_footsteps(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(606)
    total = np.zeros(int(sr * 3.4), dtype=np.float32)
    for i, start_s in enumerate([0.15, 0.92, 1.72, 2.52]):
        dur = 0.28
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-t * 22.0)
        thud = 0.65 * np.sin(2 * np.pi * (85.0 + i * 4) * t) * np.exp(-t * 28.0)
        grit = 0.45 * _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, [500, 3200], "band", 2) * env
        step = (thud + grit) * (0.7 + 0.08 * i)
        s = int(start_s * sr)
        total[s : s + len(step)] += step
    return total * 0.85


def _synth_heartbeat(sr: int = 48000) -> np.ndarray:
    total = np.zeros(int(sr * 3.6), dtype=np.float32)
    beats = [(0.1, 1.0), (0.36, 0.72), (1.15, 1.0), (1.41, 0.72), (2.2, 1.05), (2.46, 0.78)]
    for start_s, amp in beats:
        dur = 0.25
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 68.0 * np.exp(-t * 3.5) + 32.0
        pulse = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 16.0) * amp
        s = int(start_s * sr)
        total[s : s + len(pulse)] += pulse
    return _butter_filter(total, sr, 240.0, "low", 2) * 0.9


def _synth_boom_impact(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(707)
    dur = 2.8
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    freq = 95.0 * np.exp(-t * 3.2) + 34.0
    sub = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 1.4)
    hit = _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, 600.0, "low", 2) * np.exp(-t * 8.5)
    return (sub * 0.8 + hit * 0.45) * 0.9


def _synth_static_glitch(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(808)
    dur = 0.65
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    noise = _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, [700, 4800], "band", 2)
    gate = ((np.sin(2 * np.pi * 24 * t) > -0.2).astype(np.float32)) * np.sin(np.pi * t / dur)
    return noise * gate * 0.55


def _synth_door_creak(sr: int = 48000) -> np.ndarray:
    dur = 1.6
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    f0 = 310.0 + 180.0 * np.sin(2 * np.pi * 0.7 * t) + 35.0 * np.sin(2 * np.pi * 11.0 * t)
    phase = 2 * np.pi * np.cumsum(f0) / sr
    creak = (0.5 * np.sin(phase) + 0.35 * np.sin(2.03 * phase) + 0.2 * np.sin(3.11 * phase))
    env = np.sin(np.pi * t / dur) ** 1.4
    return _butter_filter(creak * env, sr, [240, 2600], "band", 2) * 0.6


def _synth_chapter_chime(sr: int = 48000) -> np.ndarray:
    dur = 2.2
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    chime = (
        0.55 * np.sin(2 * np.pi * 523.25 * t) * np.exp(-t * 2.1)
        + 0.35 * np.sin(2 * np.pi * 783.99 * t) * np.exp(-t * 2.6)
        + 0.20 * np.sin(2 * np.pi * 1046.5 * t) * np.exp(-t * 3.4)
    )
    attack = np.minimum(1.0, t / 0.015)
    return chime * attack * 0.7


def _synth_heavy_horror_drone(sr: int = 48000, duration: float = 60.0) -> np.ndarray:
    """Nhạc nền kinh dị nặng đô: sub-bass sâu 41Hz, tritone rợn, tiếng kim loại kéo trầm & sóng gió tối."""
    rng = np.random.default_rng(109)
    n = int(sr * duration)
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)
    lfo1 = 0.45 + 0.55 * np.sin(2 * np.pi * 0.042 * t)
    lfo2 = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.073 * t + 0.9)) ** 2
    sub = 0.52 * np.sin(2 * np.pi * 41.2 * t + 0.3 * np.sin(2 * np.pi * 0.06 * t))
    fifth = 0.24 * np.sin(2 * np.pi * 61.74 * t)
    tritone = 0.18 * lfo1 * np.sin(2 * np.pi * 87.31 * t)
    dissonance = 0.10 * lfo2 * np.sin(2 * np.pi * 185.0 * t + 0.6 * np.sin(2 * np.pi * 0.19 * t))
    dark_air = 0.18 * lfo2 * _butter_filter(_make_pink_noise(n, rng), sr, [85, 520], "band", 2)
    bow_shimmer = 0.09 * lfo1 * _butter_filter(_make_pink_noise(n, rng), sr, [900, 2100], "band", 2)
    mix = _butter_filter(sub + fifth + tritone + dissonance + dark_air + bow_shimmer, sr, 1800.0, "low", 2)
    return _crossfade_loop(mix * 0.62, int(sr * 3.0))


def _synth_riser_tension(sr: int = 48000) -> np.ndarray:
    """Tiếng kéo căng tăng dần (4 giây) trước cú hù hoặc cao trào kinh dị."""
    rng = np.random.default_rng(909)
    dur = 4.0
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    prog = (t / dur) ** 1.8
    freq = 65.0 + 360.0 * prog
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    tone = 0.42 * np.sin(phase) + 0.28 * np.sin(1.414 * phase) + 0.15 * np.sin(2.02 * phase)
    sweep_noise = _butter_filter(_make_pink_noise(n, rng), sr, [350, 4200], "band", 2) * (0.15 + 0.70 * prog)
    env = (prog ** 0.9) * np.minimum(1.0, (dur - t) / 0.04)
    return (tone * 0.65 + sweep_noise * 0.55) * env * 0.92


def _synth_wall_crack(sr: int = 48000) -> np.ndarray:
    """Tiếng rắc khô lạnh (tường nứt / gạch xê dịch / gỗ gãy)."""
    rng = np.random.default_rng(910)
    dur = 0.75
    n = int(sr * dur)
    out = np.zeros(n, dtype=np.float32)
    for start_s, gain, band in [(0.03, 0.95, [900, 5200]), (0.08, 0.65, [600, 3400]), (0.19, 0.80, [1100, 6000])]:
        d = 0.14
        m = int(sr * d)
        tt = np.linspace(0, d, m, endpoint=False, dtype=np.float32)
        burst = _butter_filter(rng.standard_normal(m).astype(np.float32), sr, band, "band", 2)
        snap = (burst * 0.75 + 0.35 * np.sin(2 * np.pi * 240.0 * tt * np.exp(-tt * 14.0))) * np.exp(-tt * 38.0) * gain
        idx = int(start_s * sr)
        out[idx : idx + m] += snap
    return out * 0.9


def _synth_cold_breath(sr: int = 48000) -> np.ndarray:
    """Tiếng thở lạnh chậm sát tai trong bóng tối."""
    rng = np.random.default_rng(911)
    dur = 3.2
    n = int(sr * dur)
    pink = _make_pink_noise(n, rng)
    air = _butter_filter(pink, sr, [450, 2600], "band", 2)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    inhale = np.exp(-((t - 0.75) / 0.32) ** 2) * 0.65
    exhale = np.exp(-((t - 2.10) / 0.48) ** 2) * 0.95
    return air * (inhale + exhale) * 0.78


def _synth_metal_drop(sr: int = 48000) -> np.ndarray:
    """Tiếng vật kim loại / chìa khóa / lon rỗng rơi lăn trên nền gạch."""
    rng = np.random.default_rng(912)
    dur = 1.9
    n = int(sr * dur)
    out = np.zeros(n, dtype=np.float32)
    for start_s, gain, scale in [(0.04, 1.0, 1.0), (0.34, 0.58, 1.06), (0.58, 0.35, 1.12), (0.78, 0.22, 0.97)]:
        d = 0.45
        m = int(sr * d)
        tt = np.linspace(0, d, m, endpoint=False, dtype=np.float32)
        ring = (
            0.40 * np.sin(2 * np.pi * 1180.0 * scale * tt) * np.exp(-tt * 14.0)
            + 0.32 * np.sin(2 * np.pi * 2410.0 * scale * tt) * np.exp(-tt * 19.0)
            + 0.22 * np.sin(2 * np.pi * 3870.0 * scale * tt) * np.exp(-tt * 24.0)
            + 0.25 * _butter_filter(rng.standard_normal(m).astype(np.float32), sr, [1200, 6500], "band", 2) * np.exp(-tt * 42.0)
        ) * gain
        idx = int(start_s * sr)
        end = min(n, idx + m)
        out[idx:end] += ring[: end - idx]
    return out * 0.85


def ensure_starter_audio_pack(workspace_root: str | Path, overwrite: bool = False, sr: int = 48000) -> Dict[str, Path]:
    """Tạo trọn bộ nhạc nền, ambience và SFX cơ bản nếu trong Drive chưa có file nào."""
    assets = Path(workspace_root) / "assets"
    specs = {
        "music/horror/starter_dark_drone.wav": lambda: _synth_dark_drone(sr),
        "music/horror/starter_heavy_horror_drone.wav": lambda: _synth_heavy_horror_drone(sr),
        "music/remake/starter_remake_bg.wav": lambda: _synth_warm_pad(sr, 60.0, (146.83, 174.61, 220.0, 261.63)),
        "music/audiobook/starter_night_pad.wav": lambda: _synth_warm_pad(sr, 60.0, (130.81, 164.81, 196.0, 246.94)),
        "ambience/mua_dem.wav": lambda: _synth_rain(sr),
        "ambience/den_re.wav": lambda: _synth_fluorescent_hum(sr),
        "ambience/gio_dem.wav": lambda: _synth_night_wind(sr),
        "sfx/go_cua.wav": lambda: _synth_door_knock(sr),
        "sfx/buoc_chan.wav": lambda: _synth_footsteps(sr),
        "sfx/nhip_tim.wav": lambda: _synth_heartbeat(sr),
        "sfx/boom_impact.wav": lambda: _synth_boom_impact(sr),
        "sfx/static_glitch.wav": lambda: _synth_static_glitch(sr),
        "sfx/cua_keo_ket.wav": lambda: _synth_door_creak(sr),
        "sfx/riser_cang.wav": lambda: _synth_riser_tension(sr),
        "sfx/tieng_rac.wav": lambda: _synth_wall_crack(sr),
        "sfx/tieng_tho.wav": lambda: _synth_cold_breath(sr),
        "sfx/kim_loai_roi.wav": lambda: _synth_metal_drop(sr),
        "sfx/chuyen_chuong.wav": lambda: _synth_chapter_chime(sr),
    }

    created = 0
    result: Dict[str, Path] = {}
    for rel, builder in specs.items():
        target = assets / rel
        result[rel] = target
        if target.exists() and target.stat().st_size > 1000 and not overwrite:
            continue
        _save_wav(target, builder(), sr=sr)
        created += 1

    if created:
        print(f"[AUDIO PACK] Đã tự tổng hợp {created} file âm thanh sạch bản quyền trong {assets}")
    else:
        print(f"[AUDIO PACK] Kho âm thanh khởi động đã sẵn sàng tại {assets}")
    return result


def pick_music_track(workspace_root: str | Path, category: str, preferred_name: str = "") -> Path:
    """Ưu tiên chọn nhạc người dùng tự tải vào /assets/music/<category>/, fallback về starter."""
    folder = Path(workspace_root) / "assets" / "music" / category
    folder.mkdir(parents=True, exist_ok=True)
    exts = {".wav", ".mp3", ".m4a", ".flac", ".ogg"}
    files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts])
    if preferred_name:
        for p in files:
            if p.name.lower() == preferred_name.lower() or p.stem.lower() == preferred_name.lower():
                return p
    user_files = [p for p in files if not p.name.startswith("starter_")]
    if user_files:
        return user_files[0]
    if files:
        return files[0]
    ensure_starter_audio_pack(workspace_root)
    files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts])
    return files[0]
