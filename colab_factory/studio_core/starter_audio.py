"""Bộ sinh kho nhạc nền, ambience và 24 SFX kinh dị + studio 100% sạch bản quyền (NumPy/SciPy).

Mục đích: Giúp người dùng chưa có kho nhạc nền/SFX vẫn sản xuất được ngay cả 3 luồng Colab từ Ngày 1
với không khí kinh dị nặng đô và đa dạng bối cảnh (phòng trọ, chung cư, bệnh viện, rừng núi, tâm linh).
Chỉ tạo những file chưa tồn tại — tuyệt đối không ghi đè nhạc/SFX thật tải từ YouTube Audio Library / Pixabay.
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
    if signal.ndim == 2:
        fade = fade[:, None]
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


def _add_dark_reverb(x: np.ndarray, sr: int = 48000, decay: float = 0.42, wet: float = 0.35) -> np.ndarray:
    """Thêm vang phòng tối đa phản xạ (multi-tap room reverb) cho SFX & piano kinh dị có chiều sâu."""
    taps_ms = [29, 53, 89, 137, 211, 317, 449]
    pad = int(sr * 0.65)
    out = np.zeros(len(x) + pad, dtype=np.float32)
    out[: len(x)] = x
    rev = np.zeros_like(out)
    for i, ms in enumerate(taps_ms):
        d = int(sr * ms / 1000.0)
        g = (decay ** (i + 1)) * (1.0 if i % 2 == 0 else -0.88)
        rev[d : d + len(x)] += x * g
    rev = _butter_filter(rev, sr, 2400.0, "low", 2)
    return (out + rev * wet).astype(np.float32)


# ==============================================================================
# 1. NHẠC NỀN (4 TRACK KINH DỊ + REMAKE + AUDIOBOOK)
# ==============================================================================

def _synth_dark_drone(sr: int = 48000, duration: float = 60.0) -> np.ndarray:
    rng = np.random.default_rng(101)
    t = np.linspace(0, duration, int(sr * duration), endpoint=False, dtype=np.float32)
    lfo1 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t)
    lfo2 = 0.5 + 0.5 * np.sin(2 * np.pi * 0.083 * t + 1.2)
    sub = 0.45 * np.sin(2 * np.pi * 55.0 * t)
    fifth = 0.25 * np.sin(2 * np.pi * 82.41 * t + 0.4 * np.sin(2 * np.pi * 0.07 * t))
    eerie = 0.14 * lfo1 * np.sin(2 * np.pi * 116.54 * t)
    air = 0.12 * lfo2 * _butter_filter(_make_pink_noise(len(t), rng), sr, [120, 650], "band", 2)
    mix = _butter_filter(sub + fifth + eerie + air, sr, 900.0, "low", 2)
    return _crossfade_loop(mix * 0.55, int(sr * 2.5))


def _synth_heavy_horror_drone(sr: int = 48000, duration: float = 60.0) -> np.ndarray:
    """Nhạc nền kinh dị nặng đô: sub-bass sâu 41Hz, tritone rợn, kim loại kéo trầm & sóng gió tối."""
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


def _synth_horror_tension_pulse(sr: int = 48000, duration: float = 60.0) -> np.ndarray:
    """Nhạc nền kinh dị sinh tồn / truy đuổi: mạch bass trầm 54 BPM dồn dập + hợp âm kéo căng."""
    rng = np.random.default_rng(112)
    n = int(sr * duration)
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)
    beat_hz = 54.0 / 60.0
    pulse_env = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * np.pi * beat_hz * t)) ** 4
    sub_pulse = 0.48 * np.sin(2 * np.pi * 49.0 * t) * pulse_env
    cello = 0.22 * np.sin(2 * np.pi * 73.42 * t + 0.25 * np.sin(2 * np.pi * 0.11 * t))
    tension_minor2 = 0.16 * np.sin(2 * np.pi * 77.78 * t) * (0.4 + 0.6 * np.sin(2 * np.pi * 0.05 * t) ** 2)
    scrape = 0.12 * _butter_filter(_make_pink_noise(n, rng), sr, [320, 1450], "band", 2) * (0.3 + 0.7 * pulse_env)
    mix = _butter_filter(sub_pulse + cello + tension_minor2 + scrape, sr, 1500.0, "low", 2)
    return _crossfade_loop(mix * 0.62, int(sr * 2.5))


def _synth_horror_ghost_piano(sr: int = 48000, duration: float = 60.0) -> np.ndarray:
    """Nhạc nền tâm linh ám ảnh: nốt piano lẻ trầm hơi lệch tông vang xa trên nền pad tối."""
    rng = np.random.default_rng(115)
    n = int(sr * duration)
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)
    pad = (
        0.30 * np.sin(2 * np.pi * 55.0 * t)
        + 0.18 * np.sin(2 * np.pi * 65.41 * t)
        + 0.10 * _butter_filter(_make_pink_noise(n, rng), sr, [120, 620], "band", 2)
    )
    piano = np.zeros(n, dtype=np.float32)
    # Chuỗi nốt thứ u ám thưa thớt (A minor / Phrygian) hơi detune tạo cảm giác đàn cũ
    notes = [
        (2.0, 220.0), (6.5, 233.08), (11.2, 196.0), (16.5, 164.81),
        (23.0, 220.0), (27.8, 261.63), (33.5, 233.08), (39.0, 174.61),
        (45.5, 220.0), (51.0, 164.81), (55.2, 146.83),
    ]
    for start_s, freq in notes:
        dur_n = 4.6
        m = min(int(sr * dur_n), n - int(start_s * sr))
        if m <= 0:
            continue
        tt = np.linspace(0, m / sr, m, endpoint=False, dtype=np.float32)
        env = np.minimum(1.0, tt / 0.02) * np.exp(-tt * 0.95)
        tone = (
            0.55 * np.sin(2 * np.pi * freq * tt)
            + 0.25 * np.sin(2 * np.pi * (freq * 0.996) * tt)
            + 0.15 * np.sin(2 * np.pi * (freq * 2.003) * tt) * np.exp(-tt * 1.6)
        ) * env
        idx = int(start_s * sr)
        piano[idx : idx + m] += tone * 0.34
    piano_rev = _add_dark_reverb(piano, sr=sr, decay=0.55, wet=0.52)[:n]
    mix = _butter_filter(pad + piano_rev, sr, 2400.0, "low", 2)
    return _crossfade_loop(mix * 0.60, int(sr * 3.0))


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


# ==============================================================================
# 2. AMBIENCE (4 TIẾNG MÔI TRƯỜNG CHẠY NỀN)
# ==============================================================================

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


def _synth_cold_room_tone(sr: int = 48000, duration: float = 40.0) -> np.ndarray:
    """Nền không khí phòng kín / tầng hầm lạnh lẽo rất trầm (room tone)."""
    rng = np.random.default_rng(408)
    n = int(sr * duration)
    pink = _make_pink_noise(n, rng)
    t = np.linspace(0, duration, n, endpoint=False, dtype=np.float32)
    rumble = _butter_filter(pink, sr, [45, 220], "band", 2) * 0.55
    air = _butter_filter(pink, sr, [240, 850], "band", 2) * 0.15
    breath = 0.8 + 0.2 * np.sin(2 * np.pi * 0.04 * t)
    return _crossfade_loop((rumble + air) * breath * 0.50, int(sr * 2.0))


# ==============================================================================
# 3. 24 SFX KINH DỊ ĐA BỐI CẢNH + CHUÔNG CHUYỂN CHƯƠNG
# ==============================================================================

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
    return _add_dark_reverb(total * 0.85, sr=sr, decay=0.42, wet=0.35)


def _synth_footsteps(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(606)
    total = np.zeros(int(sr * 3.4), dtype=np.float32)
    for i, start_s in enumerate([0.15, 0.92, 1.72, 2.52]):
        dur = 0.28
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-t * 22.0)
        thud = 0.65 * np.sin(2 * np.pi * (85.0 + i * 4) * t) * np.exp(-t * 28.0)
        grit = 0.45 * _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, [500, 3200], "band", 2) * env
        step = (thud + grit) * (0.7 + 0.09 * i)
        s = int(start_s * sr)
        total[s : s + len(step)] += step
    return _add_dark_reverb(total * 0.85, sr=sr, decay=0.38, wet=0.30)


def _synth_four_beat_taps(sr: int = 48000) -> np.ndarray:
    """4 tiếng cộc-cộc-cộc-cộc dồn nhịp khô lạnh rồi ngừng rồi lặp lại (bò trên nền/trần gạch)."""
    rng = np.random.default_rng(612)
    total = np.zeros(int(sr * 3.1), dtype=np.float32)
    starts = [0.10, 0.34, 0.58, 0.82, 1.55, 1.79, 2.03, 2.27]
    for i, st in enumerate(starts):
        dur = 0.11
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        env = np.exp(-t * 48.0)
        f = 420.0 + (i % 4) * 42.0
        click = (
            0.60 * np.sin(2 * np.pi * f * t * np.exp(-t * 6.0))
            + 0.40 * _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, [750, 3600], "band", 2)
        ) * env * (0.78 + 0.05 * i)
        s = int(st * sr)
        total[s : s + len(click)] += click
    return _add_dark_reverb(total * 0.88, sr=sr, decay=0.45, wet=0.38)


def _synth_dragging(sr: int = 48000) -> np.ndarray:
    """Tiếng kéo lê vật nặng / túi vải sột soạt chậm trên nền xi măng."""
    rng = np.random.default_rng(618)
    dur = 2.6
    n = int(sr * dur)
    pink = _make_pink_noise(n, rng)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    scrape = _butter_filter(pink, sr, [240, 2200], "band", 2)
    rumble = _butter_filter(pink, sr, [60, 260], "band", 2)
    env = (np.sin(np.pi * t / dur) ** 0.7) * (0.65 + 0.35 * np.sin(2 * np.pi * 2.4 * t))
    return _add_dark_reverb((scrape * 0.65 + rumble * 0.45) * env * 0.85, sr=sr, decay=0.40, wet=0.30)


def _synth_wall_scratch(sr: int = 48000) -> np.ndarray:
    """Tiếng móng tay cào rít lạnh dọc tường gạch."""
    rng = np.random.default_rng(624)
    dur = 1.9
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    noise = _butter_filter(rng.standard_normal(n).astype(np.float32), sr, [1800, 6200], "band", 3)
    screech_f = 2400.0 + 700.0 * np.sin(2 * np.pi * 3.1 * t)
    screech = np.sin(2 * np.pi * np.cumsum(screech_f) / sr) * 0.25
    env = np.sin(np.pi * t / dur) ** 0.9 * (0.55 + 0.45 * np.abs(np.sin(2 * np.pi * 5.2 * t)))
    return _add_dark_reverb((noise * 0.75 + screech) * env * 0.75, sr=sr, decay=0.45, wet=0.35)


def _synth_heartbeat(sr: int = 48000) -> np.ndarray:
    total = np.zeros(int(sr * 3.8), dtype=np.float32)
    # Tim đập nhanh dần tạo cảm giác hoảng loạn
    beats = [
        (0.10, 0.95), (0.35, 0.70),
        (1.10, 1.00), (1.34, 0.74),
        (1.98, 1.05), (2.20, 0.78),
        (2.74, 1.12), (2.94, 0.84),
    ]
    for start_s, amp in beats:
        dur = 0.24
        t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
        freq = 70.0 * np.exp(-t * 3.6) + 32.0
        pulse = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 16.0) * amp
        s = int(start_s * sr)
        total[s : s + len(pulse)] += pulse
    return _butter_filter(total, sr, 240.0, "low", 2) * 0.92


def _synth_boom_impact(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(707)
    dur = 3.0
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    freq = 98.0 * np.exp(-t * 3.2) + 32.0
    sub = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-t * 1.35)
    hit = _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, 750.0, "low", 2) * np.exp(-t * 8.0)
    return _add_dark_reverb((sub * 0.82 + hit * 0.48) * 0.92, sr=sr, decay=0.50, wet=0.35)


def _synth_stinger_screech(sr: int = 48000) -> np.ndarray:
    """Cú giật dây đàn/kim loại nghịch tai sắc lạnh (horror stinger)."""
    rng = np.random.default_rng(715)
    dur = 1.8
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    env = np.minimum(1.0, t / 0.015) * np.exp(-t * 2.2)
    f1 = 780.0 * (1.0 + 0.08 * np.sin(2 * np.pi * 9.0 * t))
    f2 = 826.0 * (1.0 + 0.06 * np.sin(2 * np.pi * 11.0 * t))
    metal = (
        0.45 * np.sin(2 * np.pi * np.cumsum(f1) / sr)
        + 0.45 * np.sin(2 * np.pi * np.cumsum(f2) / sr)
        + 0.28 * np.sin(2 * np.pi * 1610.0 * t)
        + 0.25 * _butter_filter(rng.standard_normal(n).astype(np.float32), sr, [1200, 4800], "band", 2)
    )
    return _add_dark_reverb(metal * env * 0.82, sr=sr, decay=0.52, wet=0.45)


def _synth_sub_drop(sr: int = 48000) -> np.ndarray:
    """Cú tụt tần số sub-bass sâu lạnh người (tắt điện / rớt tim)."""
    dur = 2.4
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    freq = 115.0 * np.exp(-t * 1.4) + 26.0
    sig = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.minimum(1.0, t / 0.04) * np.exp(-t * 1.1)
    return sig * 0.92


def _synth_static_glitch(sr: int = 48000) -> np.ndarray:
    rng = np.random.default_rng(808)
    dur = 0.65
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    noise = _butter_filter(rng.standard_normal(len(t)).astype(np.float32), sr, [700, 4800], "band", 2)
    gate = ((np.sin(2 * np.pi * 24 * t) > -0.2).astype(np.float32)) * np.sin(np.pi * t / dur)
    return noise * gate * 0.60


def _synth_door_creak(sr: int = 48000) -> np.ndarray:
    dur = 1.6
    t = np.linspace(0, dur, int(sr * dur), endpoint=False, dtype=np.float32)
    f0 = 310.0 + 180.0 * np.sin(2 * np.pi * 0.7 * t) + 35.0 * np.sin(2 * np.pi * 11.0 * t)
    phase = 2 * np.pi * np.cumsum(f0) / sr
    creak = 0.5 * np.sin(phase) + 0.35 * np.sin(2.03 * phase) + 0.2 * np.sin(3.11 * phase)
    env = np.sin(np.pi * t / dur) ** 1.4
    return _add_dark_reverb(_butter_filter(creak * env, sr, [240, 2600], "band", 2) * 0.65, sr=sr, decay=0.40, wet=0.30)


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
    return _add_dark_reverb(out * 0.9, sr=sr, decay=0.38, wet=0.30)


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
    return air * (inhale + exhale) * 0.80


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
    return _add_dark_reverb(out * 0.85, sr=sr, decay=0.40, wet=0.30)


def _synth_lock_rattle(sr: int = 48000) -> np.ndarray:
    """Tiếng chốt khóa sắt / chìa khóa xoay lạch cạch ngoài cửa."""
    rng = np.random.default_rng(915)
    dur = 1.4
    n = int(sr * dur)
    out = np.zeros(n, dtype=np.float32)
    for start_s, f_base, g in [(0.08, 1650.0, 0.9), (0.24, 2100.0, 0.7), (0.48, 1480.0, 1.0), (0.85, 920.0, 0.85)]:
        d = 0.14
        m = int(sr * d)
        tt = np.linspace(0, d, m, endpoint=False, dtype=np.float32)
        clink = (
            0.45 * np.sin(2 * np.pi * f_base * tt)
            + 0.35 * np.sin(2 * np.pi * (f_base * 1.63) * tt)
            + 0.30 * _butter_filter(rng.standard_normal(m).astype(np.float32), sr, [1400, 6000], "band", 2)
        ) * np.exp(-tt * 34.0) * g
        idx = int(start_s * sr)
        out[idx : idx + m] += clink
    return _add_dark_reverb(out * 0.85, sr=sr, decay=0.35, wet=0.25)


def _synth_light_switch_pop(sr: int = 48000) -> np.ndarray:
    """Tiếng bóng đèn huỳnh quang nổ bụp tắt phụt + tiếng điện rè ngắn."""
    rng = np.random.default_rng(918)
    dur = 1.1
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    pop = _butter_filter(rng.standard_normal(n).astype(np.float32), sr, [300, 4200], "band", 2) * np.exp(-t * 55.0)
    buzz = (0.35 * np.sin(2 * np.pi * 100.0 * t) + 0.25 * np.sin(2 * np.pi * 200.0 * t)) * np.exp(-t * 4.5)
    return _add_dark_reverb((pop * 0.85 + buzz * 0.35) * 0.9, sr=sr, decay=0.35, wet=0.25)


def _synth_water_drip(sr: int = 48000) -> np.ndarray:
    """Tiếng giọt nước rơi chậm vang trong phòng tắm / tầng hầm trống."""
    total = np.zeros(int(sr * 3.4), dtype=np.float32)
    for start_s, f0 in [(0.20, 1050.0), (1.35, 1180.0), (2.45, 980.0)]:
        d = 0.14
        m = int(sr * d)
        tt = np.linspace(0, d, m, endpoint=False, dtype=np.float32)
        freq = f0 + 920.0 * (tt / d) ** 1.3
        drop = np.sin(2 * np.pi * np.cumsum(freq) / sr) * np.exp(-tt * 30.0)
        idx = int(start_s * sr)
        total[idx : idx + m] += drop * 0.78
    return _add_dark_reverb(total, sr=sr, decay=0.58, wet=0.55)


def _synth_ceiling_fan_creak(sr: int = 48000) -> np.ndarray:
    """Tiếng quạt trần cũ quay cọt kẹt đều đặn trong phòng trọ đêm."""
    rng = np.random.default_rng(922)
    dur = 3.6
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    whoosh = _butter_filter(_make_pink_noise(n, rng), sr, [120, 680], "band", 2) * (0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * 1.45 * t)))
    squeak_gate = (np.sin(2 * np.pi * 1.45 * t) > 0.82).astype(np.float32)
    squeak = np.sin(2 * np.pi * (860.0 + 90.0 * np.sin(2 * np.pi * 14.0 * t)) * t) * squeak_gate * 0.25
    env = np.minimum(1.0, t / 0.25) * np.minimum(1.0, (dur - t) / 0.35)
    return (whoosh * 0.55 + squeak) * env * 0.78


def _synth_phone_vibrate(sr: int = 48000) -> np.ndarray:
    """Tiếng điện thoại rung 2 nhịp trên nền gạch / bàn gỗ."""
    dur = 1.8
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    gate = ((t >= 0.12) & (t <= 0.62)).astype(np.float32) + ((t >= 0.95) & (t <= 1.45)).astype(np.float32)
    vib = (0.55 * np.sin(2 * np.pi * 145.0 * t) + 0.35 * np.sin(2 * np.pi * 290.0 * t) + 0.20 * np.sin(2 * np.pi * 72.5 * t))
    return vib * gate * 0.72


def _synth_hospital_monitor(sr: int = 48000) -> np.ndarray:
    """Tiếng máy đo nhịp tim bệnh viện: 3 nhịp bíp... rồi kéo dài flatline rợn người."""
    dur = 3.8
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    gate = (
        ((t >= 0.15) & (t <= 0.29)).astype(np.float32)
        + ((t >= 0.95) & (t <= 1.09)).astype(np.float32)
        + ((t >= 1.75) & (t <= 1.89)).astype(np.float32)
        + ((t >= 2.35) & (t <= 3.65)).astype(np.float32)
    )
    beep = np.sin(2 * np.pi * 1020.0 * t) * gate
    return _add_dark_reverb(beep * 0.55, sr=sr, decay=0.35, wet=0.25)


def _synth_wind_howl_crack(sr: int = 48000) -> np.ndarray:
    """Tiếng gió rít lạnh qua khe cửa hẹp."""
    rng = np.random.default_rng(928)
    dur = 3.2
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    f = 420.0 + 210.0 * np.sin(np.pi * t / dur)
    whistle = np.sin(2 * np.pi * np.cumsum(f) / sr) * 0.30
    air = _butter_filter(_make_pink_noise(n, rng), sr, [350, 1400], "band", 3) * 0.65
    env = np.sin(np.pi * t / dur) ** 1.2
    return _add_dark_reverb((whistle + air) * env * 0.72, sr=sr, decay=0.45, wet=0.35)


def _synth_distant_thunder(sr: int = 48000) -> np.ndarray:
    """Tiếng sấm rền trầm xa trong đêm mưa."""
    rng = np.random.default_rng(932)
    dur = 4.2
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    pink = _make_pink_noise(n, rng)
    rumble = _butter_filter(pink, sr, [32, 190], "band", 2)
    crack = _butter_filter(pink, sr, [220, 1100], "band", 2) * np.exp(-((t - 0.55) / 0.22) ** 2)
    env = np.minimum(1.0, t / 0.35) * np.exp(-t * 0.65) * (0.75 + 0.25 * np.sin(2 * np.pi * 2.1 * t))
    return (rumble * 0.85 + crack * 0.35) * env * 0.92


def _synth_midnight_clock(sr: int = 48000) -> np.ndarray:
    """Tiếng kim đồng hồ tích tắc nặng nề lúc nửa đêm (8 nhịp)."""
    rng = np.random.default_rng(936)
    total = np.zeros(int(sr * 4.2), dtype=np.float32)
    for i in range(8):
        st = 0.15 + i * 0.50
        d = 0.04
        m = int(sr * d)
        tt = np.linspace(0, d, m, endpoint=False, dtype=np.float32)
        f = 1950.0 if i % 2 == 0 else 1520.0
        tick = (
            0.55 * np.sin(2 * np.pi * f * tt)
            + 0.45 * _butter_filter(rng.standard_normal(m).astype(np.float32), sr, [1200, 5200], "band", 2)
        ) * np.exp(-tt * 95.0)
        idx = int(st * sr)
        total[idx : idx + m] += tick * 0.85
    return _add_dark_reverb(total, sr=sr, decay=0.45, wet=0.38)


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


def _synth_remake_dramatic(sr: int = 48000, dur: float = 48.0) -> np.ndarray:
    """Nhạc nền Remake kịch tính / review phim hành động: bass pulse đều + chuỗi hợp âm thứ điện ảnh."""
    n = int(sr * dur)
    t = np.linspace(0, dur, n, endpoint=False, dtype=np.float32)
    # 112 BPM eighth-note pulse
    bpm = 112.0
    step_s = 60.0 / bpm / 2.0
    chords = [
        (110.00, 164.81, 220.00, 261.63),  # Am
        (87.31, 130.81, 174.61, 220.00),   # F
        (98.00, 146.83, 196.00, 246.94),   # G
        (82.41, 123.47, 164.81, 207.65),   # E
    ]
    bar_s = (60.0 / bpm) * 4.0
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    num_steps = int(dur / step_s)
    for k in range(num_steps):
        st = k * step_s
        idx = int(st * sr)
        m = min(int(step_s * 1.4 * sr), n - idx)
        if m <= 10:
            break
        lt = np.arange(m, dtype=np.float32) / sr
        ch = chords[int(st / bar_s) % len(chords)]
        accent = 1.0 if (k % 4 == 0) else (0.72 if k % 2 == 0 else 0.52)
        env = np.minimum(1.0, lt / 0.010) * np.exp(-lt * 7.5) * accent
        bass = (np.sin(2 * np.pi * ch[0] * lt) + 0.35 * np.sin(2 * np.pi * ch[0] * 2.0 * lt)) * env * 0.48
        # Soft kick on downbeats
        if k % 4 == 0:
            kf = 88.0 * np.exp(-lt * 22.0) + 42.0
            bass += np.sin(2 * np.pi * np.cumsum(kf) / sr) * np.exp(-lt * 16.0) * 0.35
        pad_env = np.minimum(1.0, lt / 0.06) * np.exp(-lt * 2.4)
        p_l = (np.sin(2 * np.pi * ch[1] * lt) * 0.22 + np.sin(2 * np.pi * ch[2] * lt) * 0.16) * pad_env
        p_r = (np.sin(2 * np.pi * ch[2] * lt) * 0.18 + np.sin(2 * np.pi * ch[3] * lt) * 0.15) * pad_env
        left[idx : idx + m] += bass + p_l
        right[idx : idx + m] += bass + p_r
    left = _butter_filter(left, sr, 2400.0, btype="low", order=2)
    right = _butter_filter(right, sr, 2400.0, btype="low", order=2)
    stereo = np.stack([left, right], axis=1)
    stereo = _crossfade_loop(stereo, int(sr * 2.0))
    return stereo * (0.45 / (np.max(np.abs(stereo)) + 1e-7))


def _synth_remake_chill(sr: int = 48000, dur: float = 48.0) -> np.ndarray:
    """Nhạc nền Remake kể chuyện cảm động / đời sống: hợp âm electric piano êm ấm không lấn giọng."""
    n = int(sr * dur)
    chords = [
        (130.81, 164.81, 196.00, 246.94),  # Cmaj7
        (110.00, 164.81, 196.00, 261.63),  # Am7
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (146.83, 196.00, 246.94, 293.66),  # G6
    ]
    bar_s = 3.0
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    for bi in range(int(dur / bar_s)):
        st = bi * bar_s
        idx = int(st * sr)
        m = min(int(bar_s * 1.15 * sr), n - idx)
        if m <= 10:
            break
        lt = np.arange(m, dtype=np.float32) / sr
        ch = chords[bi % len(chords)]
        env = np.minimum(1.0, lt / 0.045) * np.exp(-lt * 0.85)
        sig_l = sum(np.sin(2 * np.pi * f * lt) * (0.30 if j == 0 else 0.20) for j, f in enumerate(ch)) * env
        sig_r = sum(np.sin(2 * np.pi * f * 1.002 * lt) * (0.28 if j == 0 else 0.21) for j, f in enumerate(ch)) * env
        left[idx : idx + m] += sig_l
        right[idx : idx + m] += sig_r
    left = _butter_filter(left, sr, 1800.0, btype="low", order=2)
    right = _butter_filter(right, sr, 1800.0, btype="low", order=2)
    stereo = np.stack([left, right], axis=1)
    stereo = _crossfade_loop(stereo, int(sr * 2.5))
    return stereo * (0.40 / (np.max(np.abs(stereo)) + 1e-7))


def _synth_remake_upbeat(sr: int = 48000, dur: float = 48.0) -> np.ndarray:
    """Nhạc nền Remake vui tươi / hài / mẹo vặt: nhịp pluck sáng nhẹ, tiết tấu gọn gàng 118 BPM."""
    n = int(sr * dur)
    bpm = 118.0
    beat_s = 60.0 / bpm
    step_s = beat_s / 2.0
    melody = [261.63, 329.63, 392.00, 329.63, 293.66, 349.23, 440.00, 349.23,
              220.00, 261.63, 329.63, 261.63, 196.00, 246.94, 293.66, 392.00]
    bass_seq = [130.81, 146.83, 110.00, 98.00]
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)
    for k in range(int(dur / step_s)):
        st = k * step_s
        idx = int(st * sr)
        m = min(int(step_s * 1.5 * sr), n - idx)
        if m <= 10:
            break
        lt = np.arange(m, dtype=np.float32) / sr
        f = melody[k % len(melody)]
        pluck = (np.sin(2 * np.pi * f * lt) + 0.28 * np.sin(2 * np.pi * f * 2.0 * lt)) * np.minimum(1.0, lt / 0.006) * np.exp(-lt * 11.0)
        pan = 0.65 if (k % 2 == 0) else 0.35
        left[idx : idx + m] += pluck * pan * 0.32
        right[idx : idx + m] += pluck * (1.0 - pan) * 0.32
        if k % 2 == 0:
            bf = bass_seq[(k // 8) % len(bass_seq)]
            b_sig = np.sin(2 * np.pi * bf * lt) * np.minimum(1.0, lt / 0.01) * np.exp(-lt * 5.5) * 0.36
            left[idx : idx + m] += b_sig
            right[idx : idx + m] += b_sig
    left = _butter_filter(left, sr, 2600.0, btype="low", order=2)
    right = _butter_filter(right, sr, 2600.0, btype="low", order=2)
    stereo = np.stack([left, right], axis=1)
    stereo = _crossfade_loop(stereo, int(sr * 2.0))
    return stereo * (0.42 / (np.max(np.abs(stereo)) + 1e-7))


STARTER_HORROR_SFX_NAMES = (
    "go_cua",
    "buoc_chan",
    "go_bon_nhip",
    "nhip_tim",
    "boom_impact",
    "stinger_giat",
    "sub_drop",
    "riser_cang",
    "static_glitch",
    "cua_keo_ket",
    "khoa_cua_lach_cach",
    "tieng_rac",
    "tieng_tho",
    "tieng_keo_le",
    "tieng_cao_tuong",
    "kim_loai_roi",
    "den_tat_bup",
    "nuoc_nho_giot",
    "quat_tran_keu",
    "chuong_dien_thoai_rung",
    "may_nhip_tim_bip",
    "gio_rit_khe_cua",
    "sam_xa",
    "dong_ho_tich_tac",
)


def ensure_starter_audio_pack(workspace_root: str | Path, overwrite: bool = False, sr: int = 48000) -> Dict[str, Path]:
    """Tạo trọn bộ 38 file nhạc nền (4 kinh dị + 4 remake + 1 audiobook), ambience và 24 SFX kinh dị sạch bản quyền nếu chưa có."""
    assets = Path(workspace_root) / "assets"
    specs = {
        # Nhạc nền (4 bản kinh dị + 4 bản remake đa phong cách + audiobook)
        "music/horror/starter_dark_drone.wav": lambda: _synth_dark_drone(sr),
        "music/horror/starter_heavy_horror_drone.wav": lambda: _synth_heavy_horror_drone(sr),
        "music/horror/starter_horror_tension_pulse.wav": lambda: _synth_horror_tension_pulse(sr),
        "music/horror/starter_horror_ghost_piano.wav": lambda: _synth_horror_ghost_piano(sr),
        "music/remake/starter_remake_bg.wav": lambda: _synth_warm_pad(sr, 60.0, (146.83, 174.61, 220.0, 261.63)),
        "music/remake/starter_remake_dramatic.wav": lambda: _synth_remake_dramatic(sr),
        "music/remake/starter_remake_chill.wav": lambda: _synth_remake_chill(sr),
        "music/remake/starter_remake_upbeat.wav": lambda: _synth_remake_upbeat(sr),
        "music/audiobook/starter_night_pad.wav": lambda: _synth_warm_pad(sr, 60.0, (130.81, 164.81, 196.0, 246.94)),
        # Ambience (4 bối cảnh đêm)
        "ambience/mua_dem.wav": lambda: _synth_rain(sr),
        "ambience/den_re.wav": lambda: _synth_fluorescent_hum(sr),
        "ambience/gio_dem.wav": lambda: _synth_night_wind(sr),
        "ambience/phong_kin_am.wav": lambda: _synth_cold_room_tone(sr),
        # 24 SFX Kinh dị đa bối cảnh
        "sfx/go_cua.wav": lambda: _synth_door_knock(sr),
        "sfx/buoc_chan.wav": lambda: _synth_footsteps(sr),
        "sfx/go_bon_nhip.wav": lambda: _synth_four_beat_taps(sr),
        "sfx/nhip_tim.wav": lambda: _synth_heartbeat(sr),
        "sfx/boom_impact.wav": lambda: _synth_boom_impact(sr),
        "sfx/stinger_giat.wav": lambda: _synth_stinger_screech(sr),
        "sfx/sub_drop.wav": lambda: _synth_sub_drop(sr),
        "sfx/riser_cang.wav": lambda: _synth_riser_tension(sr),
        "sfx/static_glitch.wav": lambda: _synth_static_glitch(sr),
        "sfx/cua_keo_ket.wav": lambda: _synth_door_creak(sr),
        "sfx/khoa_cua_lach_cach.wav": lambda: _synth_lock_rattle(sr),
        "sfx/tieng_rac.wav": lambda: _synth_wall_crack(sr),
        "sfx/tieng_tho.wav": lambda: _synth_cold_breath(sr),
        "sfx/tieng_keo_le.wav": lambda: _synth_dragging(sr),
        "sfx/tieng_cao_tuong.wav": lambda: _synth_wall_scratch(sr),
        "sfx/kim_loai_roi.wav": lambda: _synth_metal_drop(sr),
        "sfx/den_tat_bup.wav": lambda: _synth_light_switch_pop(sr),
        "sfx/nuoc_nho_giot.wav": lambda: _synth_water_drip(sr),
        "sfx/quat_tran_keu.wav": lambda: _synth_ceiling_fan_creak(sr),
        "sfx/chuong_dien_thoai_rung.wav": lambda: _synth_phone_vibrate(sr),
        "sfx/may_nhip_tim_bip.wav": lambda: _synth_hospital_monitor(sr),
        "sfx/gio_rit_khe_cua.wav": lambda: _synth_wind_howl_crack(sr),
        "sfx/sam_xa.wav": lambda: _synth_distant_thunder(sr),
        "sfx/dong_ho_tich_tac.wav": lambda: _synth_midnight_clock(sr),
        # Audiobook chime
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
        print(f"[AUDIO PACK] Kho âm thanh khởi động ({len(specs)} file) đã sẵn sàng tại {assets}")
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
