"""Bộ trộn âm thanh tự động chuẩn 4 Track (Horror), Auto-Ducking (Remake A) và Nghe Đêm (Audiobook)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .colab_env import probe_duration, run_ffmpeg


_AMIX_HAS_NORMALIZE: Optional[bool] = None


def _amix_normalize_flag() -> str:
    global _AMIX_HAS_NORMALIZE
    if _AMIX_HAS_NORMALIZE is None:
        try:
            res = subprocess.run(
                ["ffmpeg", "-hide_banner", "-h", "filter=amix"],
                capture_output=True, text=True, timeout=10,
            )
            _AMIX_HAS_NORMALIZE = "normalize" in res.stdout
        except Exception:
            _AMIX_HAS_NORMALIZE = False
    return ":normalize=0" if _AMIX_HAS_NORMALIZE else ""


def _build_mute_volume_expr(mute_windows: List[Tuple[float, float]]) -> str:
    """Tạo biểu thức volume FFmpeg hạ mượt nhạc nền về 0 tại các khoảng [NHẠC TẮT] trước cú twist."""
    if not mute_windows:
        return "1"
    terms = []
    for s, e in mute_windows:
        s = max(0.2, float(s))
        e = max(s + 0.3, float(e))
        fade_in_end = e + 0.40
        fade_out_start = max(0.0, s - 0.18)
        term = (
            f"if(between(t,{fade_out_start:.3f},{s:.3f}),({s:.3f}-t)/0.180,"
            f"if(between(t,{s:.3f},{e:.3f}),0,"
            f"if(between(t,{e:.3f},{fade_in_end:.3f}),(t-{e:.3f})/0.400,1)))"
        )
        terms.append(f"({term})")
    return "*".join(terms)


def master_voice_track(
    in_wav: Path,
    out_wav: Path,
    target_lufs: float = -14.0,
    true_peak: float = -2.0,
    hpf_hz: int = 80,
) -> Path:
    """Chuẩn hóa Track 1 (Giọng đọc): cắt trầm dưới 80Hz, nén nhẹ, chuẩn LUFS phát loa điện thoại rõ."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    af = (
        f"highpass=f={hpf_hz},"
        f"acompressor=threshold=-20dB:ratio=2.5:attack=15:release=180:makeup=2,"
        f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=9,"
        f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(in_wav), "-af", af, "-c:a", "pcm_s16le", str(out_wav),
    ]
    run_ffmpeg(cmd, "MasterVoice")
    return out_wav


def mix_horror_4track(
    voice_wav: Path,
    music_path: Optional[Path],
    ambience_path: Optional[Path],
    sfx_events: List[Dict[str, Any]],
    mute_windows: List[Tuple[float, float]],
    sfx_dir: Path,
    out_wav: Path,
    voice_lufs: float = -14.0,
    music_db: float = -24.0,
    ambience_db: float = -30.0,
    sfx_db: float = -16.0,
) -> Path:
    """Trộn chuẩn 4 Track theo AI_Content_Studio_Knowledge_Base_v2.md:
    Track 1: Voice (-14 LUFS)
    Track 2: Dark Ambient (-24dB, tự tắt mượt tại [NHẠC TẮT])
    Track 3: Ambience mưa/đèn rè (-30dB)
    Track 4: SFX đặt đúng mili-giây (-16dB)
    """
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    mastered_voice = out_wav.with_name("_tmp_master_voice.wav")
    master_voice_track(voice_wav, mastered_voice, target_lufs=voice_lufs, hpf_hz=80)
    total_dur = probe_duration(mastered_voice) + 1.5

    cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    # Input 0: Voice
    cmd += ["-i", str(mastered_voice)]
    filter_parts: List[str] = [
        f"[0:a]apad=whole_dur={total_dur:.3f},aformat=sample_rates=48000:channel_layouts=stereo[v0]"
    ]
    mix_labels: List[str] = ["[v0]"]
    next_idx = 1

    # Input 1 (optional): Dark Ambient Music với tự động ngắt trước twist
    if music_path and music_path.exists():
        cmd += ["-stream_loop", "-1", "-i", str(music_path)]
        mute_expr = _build_mute_volume_expr(mute_windows)
        fade_out_t = max(0.5, total_dur - 2.5)
        filter_parts.append(
            f"[{next_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={music_db}dB,"
            f"volume='{mute_expr}':eval=frame,"
            f"afade=t=in:st=0:d=2.0,afade=t=out:st={fade_out_t:.3f}:d=2.5[m1]"
        )
        mix_labels.append("[m1]")
        next_idx += 1

    # Input 2 (optional): Ambience nền (mưa đêm / đèn huỳnh quang rè)
    if ambience_path and ambience_path.exists():
        cmd += ["-stream_loop", "-1", "-i", str(ambience_path)]
        fade_out_t = max(0.5, total_dur - 2.0)
        filter_parts.append(
            f"[{next_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
            f"aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={ambience_db}dB,"
            f"afade=t=in:st=0:d=1.5,afade=t=out:st={fade_out_t:.3f}:d=2.0[a2]"
        )
        mix_labels.append("[a2]")
        next_idx += 1

    # Track 4: SFX đặt đúng mốc thời gian (ms)
    valid_sfx: List[Tuple[Path, int]] = []
    for ev in sfx_events:
        name = str(ev.get("sfx_name", "")).strip()
        time_sec = float(ev.get("time_sec", 0.0))
        if not name:
            continue
        found = None
        for ext in ("", ".wav", ".mp3", ".ogg"):
            cand = sfx_dir / f"{name}{ext}"
            if cand.exists():
                found = cand
                break
        if found:
            valid_sfx.append((found, max(0, int(round(time_sec * 1000)))))
        else:
            print(f"[MIX] Bỏ qua SFX chưa có file: {name} (hãy đặt trong {sfx_dir})")

    for s_i, (sfx_path, delay_ms) in enumerate(valid_sfx):
        cmd += ["-i", str(sfx_path)]
        lbl = f"[s{s_i}]"
        filter_parts.append(
            f"[{next_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={sfx_db}dB,adelay={delay_ms}|{delay_ms}{lbl}"
        )
        mix_labels.append(lbl)
        next_idx += 1

    norm_flag = _amix_normalize_flag()
    inputs_str = "".join(mix_labels)
    filter_parts.append(
        f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0{norm_flag},"
        f"alimiter=limit=0.92[out]"
    )

    cmd += [
        "-filter_complex", ";".join(filter_parts),
        "-map", "[out]",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    run_ffmpeg(cmd, "Horror4TrackMix")
    mastered_voice.unlink(missing_ok=True)
    print(f"[MIX] ✓ Đã trộn xong bản 4-Track Horror ({total_dur/60:.1f} phút, {len(valid_sfx)} SFX, {len(mute_windows)} cú ngắt nhạc)")
    return out_wav


def mix_remake_mode_a(
    voice_wav: Path,
    clean_music_path: Optional[Path],
    out_wav: Path,
    voice_lufs: float = -14.0,
    music_db: float = -22.0,
) -> Path:
    """Trộn âm thanh Chế độ A (Remake sạch bản quyền): Voice -14 LUFS + Nhạc nền sạch tự Auto-Ducking."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    mastered_voice = out_wav.with_name("_tmp_remake_voice.wav")
    master_voice_track(voice_wav, mastered_voice, target_lufs=voice_lufs, hpf_hz=85)
    total_dur = probe_duration(mastered_voice)

    if not clean_music_path or not clean_music_path.exists():
        mastered_voice.replace(out_wav)
        return out_wav

    norm_flag = _amix_normalize_flag()
    fade_out_t = max(0.5, total_dur - 1.5)
    fc = (
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[v_mix][v_sc];"
        f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=48000:channel_layouts=stereo,"
        f"volume={music_db}dB,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_t:.3f}:d=1.5[m_raw];"
        f"[m_raw][v_sc]sidechaincompress=threshold=0.03:ratio=5:attack=40:release=450[m_duck];"
        f"[v_mix][m_duck]amix=inputs=2:duration=first:dropout_transition=0{norm_flag},"
        f"alimiter=limit=0.94[out]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(mastered_voice),
        "-stream_loop", "-1", "-i", str(clean_music_path),
        "-filter_complex", fc,
        "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    run_ffmpeg(cmd, "RemakeModeAMix")
    mastered_voice.unlink(missing_ok=True)
    print(f"[MIX] ✓ Đã trộn âm thanh Chế độ A (Nhạc sạch + Auto-Ducking) -> {out_wav.name}")
    return out_wav


def mix_audiobook_night(
    voice_wav: Path,
    music_path: Optional[Path],
    out_wav: Path,
    voice_lufs: float = -16.0,
    music_db: float = -26.0,
) -> Path:
    """Trộn âm thanh chuẩn Nghe Đêm / Audiobook (-16 LUFS êm dịu, không giật mình)."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    mastered_voice = out_wav.with_name("_tmp_book_voice.wav")
    master_voice_track(voice_wav, mastered_voice, target_lufs=voice_lufs, hpf_hz=75)
    total_dur = probe_duration(mastered_voice) + 2.0

    if not music_path or not music_path.exists():
        mastered_voice.replace(out_wav)
        return out_wav

    norm_flag = _amix_normalize_flag()
    fade_out_t = max(1.0, total_dur - 3.0)
    fc = (
        f"[0:a]apad=whole_dur={total_dur:.3f},aformat=sample_rates=48000:channel_layouts=stereo[v0];"
        f"[1:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=48000:channel_layouts=stereo,"
        f"volume={music_db}dB,afade=t=in:st=0:d=2.5,afade=t=out:st={fade_out_t:.3f}:d=3.0[m1];"
        f"[v0][m1]amix=inputs=2:duration=first:dropout_transition=0{norm_flag},"
        f"alimiter=limit=0.90[out]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(mastered_voice),
        "-stream_loop", "-1", "-i", str(music_path),
        "-filter_complex", fc,
        "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(out_wav),
    ]
    run_ffmpeg(cmd, "AudiobookNightMix")
    mastered_voice.unlink(missing_ok=True)
    print(f"[MIX] ✓ Đã trộn Audiobook Nghe Đêm ({total_dur/60:.1f} phút, {voice_lufs} LUFS)")
    return out_wav
