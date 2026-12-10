"""Bộ trộn âm thanh tự động chuẩn 4 Track (Horror), Auto-Ducking (Remake A) và Nghe Đêm (Audiobook)."""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .colab_env import attempt_temp_dir, free_vram, probe_duration, probe_media, run_ffmpeg, staged_output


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


def _build_mute_volume_expr(
    mute_windows: List[Tuple[float, float]],
    fade_out_sec: float = 0.18,
    fade_in_sec: float = 0.40,
) -> str:
    """Tạo biểu thức volume FFmpeg hạ mượt hoặc cắt gắt nhạc nền về 0 tại các khoảng [NHẠC TẮT] trước cú twist."""
    if not mute_windows:
        return "1"
    terms = []
    fo = max(0.04, float(fade_out_sec))
    fi = max(0.10, float(fade_in_sec))
    for s, e in mute_windows:
        s = max(0.2, float(s))
        e = max(s + 0.3, float(e))
        fade_in_end = e + fi
        fade_out_start = max(0.0, s - fo)
        term = (
            f"if(between(t,{fade_out_start:.3f},{s:.3f}),({s:.3f}-t)/{fo:.3f},"
            f"if(between(t,{s:.3f},{e:.3f}),0,"
            f"if(between(t,{e:.3f},{fade_in_end:.3f}),(t-{e:.3f})/{fi:.3f},1)))"
        )
        terms.append(f"({term})")
    return "*".join(terms)


def resolve_sfx_file(name: str, search_dirs: List[Path]) -> Optional[Path]:
    """Tìm file SFX ưu tiên thư mục riêng của từng tập trước rồi mới tới kho assets/sfx chung."""
    clean = str(name or "").strip()
    if not clean:
        return None
    for sdir in search_dirs:
        if not sdir or not sdir.exists():
            continue
        for ext in ("", ".wav", ".mp3", ".ogg", ".flac", ".m4a"):
            cand = sdir / f"{clean}{ext}"
            if cand.exists() and cand.is_file():
                return cand
    return None


def master_voice_track(
    in_wav: Path,
    out_wav: Path,
    target_lufs: float = -14.0,
    true_peak: float = -2.0,
    hpf_hz: int = 80,
) -> Path:
    """Chuẩn hóa Track 1 (Giọng đọc): cắt trầm dưới 80Hz, nén nhẹ, chuẩn LUFS phát loa điện thoại rõ."""
    out_wav = Path(out_wav)
    af = (
        f"highpass=f={hpf_hz},"
        f"acompressor=threshold=-20dB:ratio=2.5:attack=15:release=180:makeup=2,"
        f"loudnorm=I={target_lufs}:TP={true_peak}:LRA=9,"
        f"aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo"
    )
    with staged_output(out_wav, kind="wav") as staged_wav:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(in_wav), "-af", af, "-c:a", "pcm_s16le", str(staged_wav),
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
    extra_sfx_dirs: Optional[List[Path]] = None,
    audio_style: str = "standard",  # 'standard' | 'heavy'
) -> Path:
    """Trộn chuẩn 4 Track theo Knowledge Base v2 (hỗ trợ preset 'heavy' nặng đô & thư mục SFX riêng từng tập)."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    is_heavy = str(audio_style or "standard").strip().lower() == "heavy"
    eff_music_db = float(music_db) + (2.0 if is_heavy else 0.0)
    eff_sfx_db = float(sfx_db) + (3.5 if is_heavy else 0.0)
    sfx_search_dirs = [Path(d) for d in (extra_sfx_dirs or [])] + [Path(sfx_dir)]

    with attempt_temp_dir(out_wav.parent, prefix="mix_horror") as tmp_dir:
        mastered_voice = tmp_dir / "master_voice.wav"
        master_voice_track(voice_wav, mastered_voice, target_lufs=voice_lufs, hpf_hz=80)
        total_dur = probe_duration(mastered_voice, strict=True) + 1.5

        cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        cmd += ["-i", str(mastered_voice)]
        filter_parts: List[str] = [
            f"[0:a]apad=whole_dur={total_dur:.3f},aformat=sample_rates=48000:channel_layouts=stereo[v0]"
        ]
        mix_labels: List[str] = ["[v0]"]
        next_idx = 1

        if music_path and music_path.exists():
            cmd += ["-stream_loop", "-1", "-i", str(music_path)]
            mute_expr = _build_mute_volume_expr(
                mute_windows,
                fade_out_sec=(0.08 if is_heavy else 0.18),
                fade_in_sec=(0.35 if is_heavy else 0.40),
            )
            fade_out_t = max(0.5, total_dur - 2.5)
            music_eq = "lowshelf=g=4.0:f=95," if is_heavy else ""
            filter_parts.append(
                f"[{next_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
                f"aformat=sample_rates=48000:channel_layouts=stereo,"
                f"{music_eq}"
                f"volume={eff_music_db}dB,"
                f"volume='{mute_expr}':eval=frame,"
                f"afade=t=in:st=0:d=2.0,afade=t=out:st={fade_out_t:.3f}:d=2.5[m1]"
            )
            mix_labels.append("[m1]")
            next_idx += 1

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

        valid_sfx: List[Tuple[Path, int]] = []
        for ev in sfx_events:
            name = str(ev.get("sfx_name", "")).strip()
            time_sec = float(ev.get("time_sec", 0.0))
            if not name:
                continue
            found = resolve_sfx_file(name, sfx_search_dirs)
            if found:
                valid_sfx.append((found, max(0, int(round(time_sec * 1000)))))
            else:
                print(f"[MIX] Bỏ qua SFX chưa có file: {name} (hãy đặt trong {sfx_search_dirs[0]} hoặc {sfx_dir})")

        sfx_tail = ",aecho=0.82:0.85:42:0.20" if is_heavy else ""
        for s_i, (sfx_path, delay_ms) in enumerate(valid_sfx):
            cmd += ["-i", str(sfx_path)]
            lbl = f"[s{s_i}]"
            filter_parts.append(
                f"[{next_idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"volume={eff_sfx_db}dB{sfx_tail},adelay={delay_ms}|{delay_ms}{lbl}"
            )
            mix_labels.append(lbl)
            next_idx += 1

        norm_flag = _amix_normalize_flag()
        inputs_str = "".join(mix_labels)
        filter_parts.append(
            f"{inputs_str}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0{norm_flag},"
            f"alimiter=limit=0.92[out]"
        )

        with staged_output(out_wav, kind="wav") as staged_wav:
            cmd_run = cmd + [
                "-filter_complex", ";".join(filter_parts),
                "-map", "[out]",
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(staged_wav),
            ]
            run_ffmpeg(cmd_run, "Horror4TrackMix")

    style_lbl = "Nặng đô" if is_heavy else "Chuẩn"
    print(f"[MIX] ✓ Đã trộn xong bản 4-Track Horror [{style_lbl}] ({total_dur/60:.1f} phút, {len(valid_sfx)} SFX, {len(mute_windows)} cú ngắt nhạc)")
    return out_wav


def _trim_linux_heap() -> None:
    """Trả bộ nhớ glibc arena đã giải phóng về hệ điều hành Linux (giảm mạnh nguy cơ OOM SIGKILL trên Colab 12.7GB RAM)."""
    free_vram("Pre-Demucs")
    if os.name != "nt":
        try:
            ctypes.CDLL("libc.so.6").malloc_trim(0)
        except Exception:
            pass


def _concat_wav_parts(parts: List[Path], out_wav: Path, tmp_dir: Path, tag: str) -> None:
    """Nối các khúc WAV 48kHz stereo sạch qua staged_output nguyên tử."""
    with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
        if len(parts) == 1:
            shutil.copy2(parts[0], staged_wav)
        else:
            concat_txt = tmp_dir / f"{tag}_concat.txt"
            concat_lines = [
                "file '{}'".format(str(p.resolve()).replace("\\", "/").replace("'", "'\\''"))
                for p in parts
            ]
            concat_txt.write_text("\n".join(concat_lines), encoding="utf-8")
            run_ffmpeg([
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(concat_txt),
                "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(staged_wav),
            ], f"Concat_{tag}")


def build_selective_sfx_bed(
    no_vocals_wav: Path,
    vocals_wav: Path,
    speech_intervals: List[Tuple[float, float]],
    out_wav: Path,
    *,
    pad_sec: float = 0.18,
    fade_sec: float = 0.12,
    block_sec: float = 60.0,
) -> Path:
    """Xóa giọng có chọn lọc (Selective Vocal Masking): tắt 100% tiếng nói Trung trong khung thoại,
    nhưng GIỮ NGUYÊN 100% tiếng hét, tiếng khóc, tiếng thở dốc, cười ma ở ngoài khung thoại!

    Xử lý theo từng khối 60 giây (<50MB RAM dù phim dài 2 tiếng), chuyển mượt raised-cosine 120ms không nghe vết cắt.
    """
    import numpy as np
    import soundfile as sf

    no_vocals_wav = Path(no_vocals_wav)
    vocals_wav = Path(vocals_wav)
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    if not vocals_wav.exists():
        with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
            shutil.copy2(no_vocals_wav, staged_wav)
        return out_wav

    # Gộp các khoảng thoại chồng nhau sau khi đệm ±pad_sec để mask mượt không giật cục
    raw_iv = sorted(
        (max(0.0, float(s) - pad_sec), max(0.0, float(e) + pad_sec))
        for s, e in speech_intervals
        if float(e) > float(s)
    )
    merged: List[Tuple[float, float]] = []
    for s, e in raw_iv:
        if merged and s <= merged[-1][1] + fade_sec * 0.5:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    with sf.SoundFile(str(no_vocals_wav), "r") as f_nv, sf.SoundFile(str(vocals_wav), "r") as f_v:
        sr = int(f_nv.samplerate)
        ch = int(f_nv.channels)
        n_total = min(len(f_nv), len(f_v))
        block_frames = max(sr, int(round(block_sec * sr)))
        fade_n = max(1, int(round(fade_sec * sr)))

        with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
            with sf.SoundFile(str(staged_wav), "w", samplerate=sr, channels=ch, subtype="PCM_16") as f_out:
                pos = 0
                while pos < n_total:
                    take = min(block_frames, n_total - pos)
                    nv = f_nv.read(take, dtype="float32", always_2d=True)
                    vc = f_v.read(take, dtype="float32", always_2d=True)
                    n_cur = min(len(nv), len(vc))
                    if n_cur <= 0:
                        break
                    nv = nv[:n_cur]
                    vc = vc[:n_cur]

                    # Mặc định = 1.0 (giữ tiếng hét/thở/khóc), tắt về 0.0 bên trong các khoảng lời thoại
                    gain = np.ones(n_cur, dtype=np.float32)
                    blk_end = pos + n_cur
                    for s_t, e_t in merged:
                        s_i = int(round(s_t * sr))
                        e_i = int(round(e_t * sr))
                        if e_i + fade_n <= pos:
                            continue
                        if s_i - fade_n >= blk_end:
                            break
                        # Vùng tắt hẳn tiếng nói Trung (gain = 0.0)
                        z0 = max(0, s_i - pos)
                        z1 = min(n_cur, e_i - pos)
                        if z1 > z0:
                            gain[z0:z1] = 0.0
                        # Ramp xuống mượt trước khi câu nói bắt đầu
                        fo0 = max(0, s_i - fade_n - pos)
                        fo1 = min(n_cur, s_i - pos)
                        if fo1 > fo0:
                            t_frac = (np.arange(fo0, fo1, dtype=np.float32) + pos - (s_i - fade_n)) / float(fade_n)
                            ramp = 0.5 * (1.0 + np.cos(np.pi * np.clip(t_frac, 0.0, 1.0)))
                            gain[fo0:fo1] = np.minimum(gain[fo0:fo1], ramp)
                        # Ramp lên mượt sau khi câu nói kết thúc
                        fi0 = max(0, e_i - pos)
                        fi1 = min(n_cur, e_i + fade_n - pos)
                        if fi1 > fi0:
                            t_frac = (np.arange(fi0, fi1, dtype=np.float32) + pos - e_i) / float(fade_n)
                            ramp = 0.5 * (1.0 - np.cos(np.pi * np.clip(t_frac, 0.0, 1.0)))
                            gain[fi0:fi1] = np.minimum(gain[fi0:fi1], ramp)

                    mixed = np.clip(nv + vc * gain[:, None], -0.99, 0.99)
                    f_out.write(mixed)
                    pos += n_cur

    print(
        f"[MIX] 🎭 Đã tạo nền SFX giữ tiếng hét/thở (Selective Vocal Masking: tắt giọng Trung tại {len(merged)} vùng thoại) -> {out_wav.name}"
    )
    return out_wav


def extract_original_audio_bed(
    source_video: Path,
    out_wav: Path,
    mode: str = "demucs_sfx_bed",
    has_cuda: bool = False,
    demucs_chunk_sec: float = 180.0,
    vocals_out_wav: Optional[Path] = None,
) -> Tuple[Optional[Path], str]:
    """Tách lớp âm thanh nền/SFX từ video nguồn theo 3 chế độ: demucs_sfx_bed | low_original | clean_only.

    Chế độ demucs_sfx_bed tự động trả RAM glibc, chạy trên SSD cục bộ (/tmp), khóa mốc first_pts=0 và cắt thành
    từng khúc ≤3 phút với `--segment 7 --shifts 0 -j 1` để KHÔNG BAO GIỜ bị OOM trên Colab Free 12.7GB RAM.
    Nếu truyền `vocals_out_wav`, đồng thời lưu luôn file `vocals.wav` sạch để dùng chung cho Whisper Bước 1
    và Selective Vocal Masking Bước 3 (chỉ phải chạy Demucs ĐÚNG 1 LẦN duy nhất!).
    """
    eff_mode = str(mode or "clean_only").strip().lower()
    if eff_mode == "clean_only":
        return None, "clean_only"

    source_video = Path(source_video)
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if vocals_out_wav is not None:
        vocals_out_wav = Path(vocals_out_wav)
        vocals_out_wav.parent.mkdir(parents=True, exist_ok=True)

    # Kiểm tra video nguồn có audio stream không
    try:
        info = probe_media(source_video, strict=False)
        streams = info.get("streams") or []
        has_audio = any(st.get("codec_type") == "audio" for st in streams)
        if streams and not has_audio:
            print("[MIX] Video nguồn không có âm thanh -> tự chuyển sang chế độ nhạc sạch (clean_only).")
            return None, "clean_only"
    except Exception:
        pass

    if eff_mode == "demucs_sfx_bed":
        demucs_bin = shutil.which("demucs")
        if demucs_bin is None and os.path.exists("/content"):
            print("[MIX] Đang tự cài Demucs 1 lần để tách sạch tiếng nói Trung & giữ SFX hiện trường...")
            try:
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "demucs"], check=True)
                demucs_bin = shutil.which("demucs")
            except Exception as exc:
                print(f"[MIX] ⚠️ Không thể cài Demucs tự động ({exc}) -> chuyển sang giảm nhỏ âm gốc (low_original).")
                demucs_bin = None

        if demucs_bin is None:
            print("[MIX] ⚠️ Chưa có Demucs trong môi trường hiện tại -> tự chuyển sang chế độ giữ âm gốc nhỏ (low_original).")
            eff_mode = "low_original"
        else:
            _trim_linux_heap()
            # Dùng /tmp cục bộ (NVMe) thay vì Google Drive FUSE để giảm RAM & nhanh hơn 3 lần
            local_base = Path(tempfile.gettempdir())
            try:
                with attempt_temp_dir(local_base, prefix="demucs_bed") as tmp_dir:
                    raw_stereo = tmp_dir / "src_48k_stereo.wav"
                    run_ffmpeg([
                        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                        "-i", str(source_video), "-vn",
                        "-af", "aresample=async=1:first_pts=0",
                        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                        str(raw_stereo),
                    ], "ExtractOrigStereo")
                    total_dur = probe_duration(raw_stereo, strict=True)
                    chunk_s = max(1.0, float(demucs_chunk_sec))
                    device_arg = "cuda" if has_cuda else "cpu"

                    # Cắt thành từng đoạn ≤3 phút để Demucs không bao giờ ngốn RAM toàn bộ phim cùng lúc
                    chunk_inputs: List[Path] = []
                    if total_dur <= chunk_s + min(5.0, chunk_s * 0.2):
                        chunk_inputs = [raw_stereo]
                    else:
                        t_cur = 0.0
                        ci = 0
                        while t_cur < total_dur - 0.05:
                            ch_in = tmp_dir / f"chunk_{ci:03d}.wav"
                            dur_this = min(chunk_s, total_dur - t_cur)
                            run_ffmpeg([
                                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                                "-ss", f"{t_cur:.3f}", "-t", f"{dur_this:.3f}",
                                "-i", str(raw_stereo), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                                str(ch_in),
                            ], f"DemucsSlice_{ci:03d}")
                            chunk_inputs.append(ch_in)
                            t_cur += chunk_s
                            ci += 1

                    print(
                        f"[MIX] 🎛️ Đang chạy Demucs tiết kiệm RAM ({device_arg}, {len(chunk_inputs)} đoạn) "
                        f"tách giọng nói & lớp SFX phim gốc (dùng chung cho cả Whisper & Mix)..."
                    )
                    demucs_env = {**os.environ, "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2"}
                    no_vocal_parts: List[Path] = []
                    vocal_parts: List[Path] = []
                    for ci, ch_in in enumerate(chunk_inputs):
                        demucs_out = tmp_dir / f"stems_{ci:03d}"
                        subprocess.run(
                            [
                                demucs_bin, "--two-stems=vocals", "-n", "htdemucs",
                                "--segment", "7", "--shifts", "0", "-j", "1",
                                "-d", device_arg, "-o", str(demucs_out), str(ch_in),
                            ],
                            check=True,
                            env=demucs_env,
                        )
                        no_vocs = list(demucs_out.rglob("no_vocals.wav"))
                        if not no_vocs:
                            raise FileNotFoundError(f"Demucs không xuất được no_vocals.wav ở đoạn {ci + 1}")
                        norm_nv = tmp_dir / f"nv_{ci:03d}.wav"
                        run_ffmpeg([
                            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                            "-i", str(no_vocs[0]), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                            str(norm_nv),
                        ], f"NormNoVocals_{ci:03d}")
                        no_vocal_parts.append(norm_nv)

                        if vocals_out_wav is not None:
                            vocs = list(demucs_out.rglob("vocals.wav"))
                            if vocs:
                                norm_v = tmp_dir / f"vc_{ci:03d}.wav"
                                run_ffmpeg([
                                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                                    "-i", str(vocs[0]), "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                                    str(norm_v),
                                ], f"NormVocals_{ci:03d}")
                                vocal_parts.append(norm_v)
                        shutil.rmtree(demucs_out, ignore_errors=True)
                    free_vram("DemucsBed")

                    _concat_wav_parts(no_vocal_parts, out_wav, tmp_dir, "no_vocals")
                    if vocals_out_wav is not None and len(vocal_parts) == len(no_vocal_parts) and vocal_parts:
                        _concat_wav_parts(vocal_parts, vocals_out_wav, tmp_dir, "vocals")
                print(f"[MIX] ✓ Đã tách xong lớp SFX/nền phim không còn giọng Trung -> {out_wav.name}")
                return out_wav, "demucs_sfx_bed"
            except Exception as exc:
                print(
                    f"[MIX] ⚠️ Demucs gặp lỗi tài nguyên/tiến trình ({exc}) -> tự chuyển sang chế độ giữ âm gốc nhỏ (low_original) "
                    f"để vẫn hoàn thành video an toàn!"
                )
                eff_mode = "low_original"

    # Chế độ low_original: trích âm gốc nguyên bản (khóa first_pts=0 để không trượt timeline nếu đầu MP4 trống audio)
    with staged_output(out_wav, kind="wav", use_ffprobe=False) as staged_wav:
        run_ffmpeg([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(source_video), "-vn",
            "-af", "aresample=async=1:first_pts=0",
            "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
            str(staged_wav),
        ], "ExtractLowOriginal")
    return out_wav, "low_original"


def mix_remake_mode_a(
    voice_wav: Path,
    clean_music_path: Optional[Path],
    out_wav: Path,
    voice_lufs: float = -14.0,
    music_db: float = -22.0,
    original_audio_path: Optional[Path] = None,
    original_audio_db: float = -18.0,
    original_duck_ratio: float = 6.5,
    filter_original_band: bool = False,
) -> Path:
    """Trộn âm thanh Remake (Voice -14 LUFS + tùy chọn lớp SFX/âm gốc Auto-Ducking + Nhạc nền sạch Auto-Ducking)."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    has_music = bool(clean_music_path and Path(clean_music_path).exists())
    has_orig = bool(original_audio_path and Path(original_audio_path).exists())

    # Dùng /tmp cục bộ cho remake_voice.wav trung gian để không tạo rác hàng trăm MB trong Thùng rác Google Drive
    with attempt_temp_dir(Path(tempfile.gettempdir()), prefix="mix_remake") as tmp_dir:
        mastered_voice = tmp_dir / "remake_voice.wav"
        master_voice_track(voice_wav, mastered_voice, target_lufs=voice_lufs, hpf_hz=85)
        total_dur = probe_duration(mastered_voice, strict=True)

        if not has_music and not has_orig:
            with staged_output(out_wav, kind="wav") as staged_wav:
                run_ffmpeg(
                    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mastered_voice), "-c:a", "pcm_s16le", str(staged_wav)],
                    "RemakeVoiceCopy",
                )
            return out_wav

        norm_flag = _amix_normalize_flag()
        fade_out_t = max(0.5, total_dur - 1.5)
        cmd: List[str] = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mastered_voice)]
        n_sc = (1 if has_music else 0) + (1 if has_orig else 0)
        sc_labels = [f"[v_sc{k}]" for k in range(n_sc)]
        fc_parts: List[str] = [
            f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit={1 + n_sc}[v_mix]{''.join(sc_labels)}"
        ]
        mix_labels: List[str] = ["[v_mix]"]
        in_idx = 1
        sc_idx = 0

        if has_orig:
            cmd += ["-i", str(original_audio_path)]
            band_fx = "highpass=f=150,lowpass=f=7500," if filter_original_band else ""
            fc_parts.append(
                f"[{in_idx}:a]apad=whole_dur={total_dur:.3f},atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
                f"aformat=sample_rates=48000:channel_layouts=stereo,"
                f"{band_fx}volume={float(original_audio_db)}dB,"
                f"afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out_t:.3f}:d=1.2[orig_raw]"
            )
            fc_parts.append(
                f"[orig_raw]{sc_labels[sc_idx]}sidechaincompress=threshold=0.025:ratio={float(original_duck_ratio):.1f}:attack=25:release=320[orig_duck]"
            )
            mix_labels.append("[orig_duck]")
            in_idx += 1
            sc_idx += 1

        if has_music:
            cmd += ["-stream_loop", "-1", "-i", str(clean_music_path)]
            fc_parts.append(
                f"[{in_idx}:a]atrim=0:{total_dur:.3f},asetpts=PTS-STARTPTS,"
                f"aformat=sample_rates=48000:channel_layouts=stereo,"
                f"volume={float(music_db)}dB,afade=t=in:st=0:d=1.0,afade=t=out:st={fade_out_t:.3f}:d=1.5[m_raw]"
            )
            fc_parts.append(
                f"[m_raw]{sc_labels[sc_idx]}sidechaincompress=threshold=0.03:ratio=5:attack=40:release=450[m_duck]"
            )
            mix_labels.append("[m_duck]")
            in_idx += 1
            sc_idx += 1

        fc_parts.append(
            f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0{norm_flag},"
            f"alimiter=limit=0.94[out]"
        )

        with staged_output(out_wav, kind="wav") as staged_wav:
            cmd_run = cmd + [
                "-filter_complex", ";".join(fc_parts),
                "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(staged_wav),
            ]
            run_ffmpeg(cmd_run, "RemakeModeAMix")

    beds = []
    if has_orig:
        beds.append(f"SFX/Âm gốc {original_audio_db:+.0f}dB")
    if has_music:
        beds.append(f"Nhạc sạch {music_db:+.0f}dB")
    print(f"[MIX] ✓ Đã trộn âm thanh Remake (Auto-Ducking: {', '.join(beds)}) -> {out_wav.name}")
    return out_wav


def mix_audiobook_night(
    voice_wav: Path,
    music_path: Optional[Path],
    out_wav: Path,
    voice_lufs: float = -16.0,
    music_db: float = -26.0,
) -> Path:
    """Trộn âm thanh chuẩn Nghe Đêm / Audiobook (-16 LUFS êm dịu, commit nguyên tử)."""
    out_wav = Path(out_wav)
    out_wav.parent.mkdir(parents=True, exist_ok=True)

    with attempt_temp_dir(out_wav.parent, prefix="mix_book") as tmp_dir:
        mastered_voice = tmp_dir / "book_voice.wav"
        master_voice_track(voice_wav, mastered_voice, target_lufs=voice_lufs, hpf_hz=75)
        total_dur = probe_duration(mastered_voice, strict=True) + 2.0

        if not music_path or not music_path.exists():
            with staged_output(out_wav, kind="wav") as staged_wav:
                run_ffmpeg(
                    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(mastered_voice), "-c:a", "pcm_s16le", str(staged_wav)],
                    "BookVoiceCopy",
                )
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
        with staged_output(out_wav, kind="wav") as staged_wav:
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mastered_voice),
                "-stream_loop", "-1", "-i", str(music_path),
                "-filter_complex", fc,
                "-map", "[out]", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
                str(staged_wav),
            ]
            run_ffmpeg(cmd, "AudiobookNightMix")

    print(f"[MIX] ✓ Đã trộn Audiobook Nghe Đêm ({total_dur/60:.1f} phút, {voice_lufs} LUFS)")
    return out_wav
