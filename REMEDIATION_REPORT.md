# Báo Cáo Khắc Phục Lỗi P0 & Ngăn Ngừa Hồi Quy (S1A / S1B Remediation Report)

- **Ngày hoàn tất sửa lỗi:** 2026-12-09
- **Baseline trước S1A:** `07342e1`
- **Commit S1A/S1B bị Agent 2 đánh FAIL cổng P0:** `67a1ad7` (chi tiết tại [REVIEW_REPORT.md](file:///c:/AI-CONTENT/REVIEW_REPORT.md))
- **Commit khắc phục P0/P1/P2:** `06c3770` (`fix(S1A/S1B): remediate P0 defects R01-R04, P1/P2 R05-R07, and R08 ffprobe regression`)
- **Trạng thái bàn giao:** **ĐÃ SỬA VÀ KIỂM THỬ CỤC BỘ (CPU) — CHỜ AGENT 2 KIỂM THỬ & NGHIỆM THU ĐỘC LẬP** *(không tự tuyên bố S1A/S1B đã đạt nghiệm thu cuối cùng).*

---

## 1. Tóm tắt kết quả khắc phục

Toàn bộ **4 lỗi P0 (`R01`–`R04`)**, **2 lỗi P1 (`R05`–`R06`)**, **1 lỗi P2 (`R07`)** và **1 hồi quy hiệu năng P2 (`R08`)** trong [REVIEW_REPORT.md](file:///c:/AI-CONTENT/REVIEW_REPORT.md) đã được:
1. Tái hiện độc lập bằng thực nghiệm và chuyển hóa thành **9 regression tests tự động** trong [test_p0_remediation.py](file:///c:/AI-CONTENT/colab_factory/tests/test_p0_remediation.py).
2. Chứng minh **RED 9/9 thất bại đúng bản chất lỗi** trên commit `67a1ad7` trước khi sửa ([01_before_red_log.txt](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/01_before_red_log.txt)).
3. Khắc phục tận gốc trong `studio_core/` và 3 notebook `NB01`/`NB02`/`NB03` mà **không mở rộng sang tính năng mới (S2/Q1/S3/S4/R1)** và **không sửa/hạ chuẩn bất kỳ bài test nào**.
4. Xác minh **GREEN 25/25 bài test** (16 test S1A/S1B cũ + 9 regression tests mới) trong `59.64s` ([02_after_green_log.txt](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/02_after_green_log.txt)).
5. Chạy lại chính bộ kiểm thử độc lập [review_checks.py](file:///c:/AI-CONTENT/verification_evidence/independent_s1ab/review_checks.py) của Agent 2 ở cả 3 chế độ (`adversarial`, `performance`, `replay`) vào thư mục bằng chứng mới [verification_evidence/p0_remediation/](file:///c:/AI-CONTENT/verification_evidence/p0_remediation) (giữ nguyên vẹn hoàn toàn `verification_evidence/independent_s1ab/`).

| Mã | Mức | Trạng thái trước sửa (`67a1ad7`) | Trạng thái sau sửa (`06c3770`) | Kiểm chứng |
|---|---|---|---|---|
| **R01** | P0 | Notebook bỏ qua `JobWriterLock`; `_save()` dính TOCTOU race mất bước | Cả 3 notebook giữ `.job.lock` ở Cell 3 + `_save()` khóa commit tuần tự (cross-thread + OS file lock) + chặn ghi nếu khác chủ khóa | `test_r01a`, `test_r01b` + `review_checks --mode adversarial` |
| **R02** | P0 | NB01 thay `input.mp4` đổi transcript (`仓库`→`机场`), Bước 2/3 vẫn ghép dub Việt cũ & đánh `done` | Lưu & đối chiếu `asr_source_sha256` + `dub_lineage`; Bước 2 & 3 ném `StaleTranslationError` khi transcript đổi mà SRT chưa đổi; vẫn giữ warm hit khi đổi video nhưng transcript giữ nguyên | `test_r02` + `review_checks --mode adversarial` |
| **R03** | P0 | Chunk WAV cắt đuôi (12.500B > 1.000B) bị tái sử dụng, cắt cụt lời nói | Xác thực RIFF/fmt/data/tail + manifest SHA-256 nguyên tử (`prepare_verified_wav_cache` / `record_verified_wav_cache`) trước & sau TTS/FX/chương trên NB01/NB02/NB03 + `VieNeuEngine` | `test_r03` + `review_checks --mode adversarial` |
| **R04** | P0 | MP4 `+faststart` cắt cụt 78% vượt qua `staged_output(..., kind="mp4")` mặc định, ghi đè master tốt | `_validate_mp4_boxes` (ISO-BMFF box walk) + `probe_media` + full decode (`≤30s`) hoặc demux packet walk + tail decode `-5s` (`>30s`) bật **mặc định** trong `validate_media`/`staged_output` | `test_r04` + `review_checks --mode adversarial` + test MP4 35s (`A_still`/`A_wave`) |
| **R05** | P1 | NB02 coi fallback v1 là ảnh thủ công; sửa `THUMB_HEADLINE` gọi lại SDXL | `is_default_fallback_image()` nhận diện chính xác fallback; lưu `scene_provenance` sau từng ảnh; tách bước `scene_images` khỏi `images_and_thumb` (**0 lần SDXL** khi sửa headline) | `test_r05` + `review_checks --mode adversarial` |
| **R06** | P1 | `outputs[].path = null` gây `TypeError` ở `summary()`; `revision = -1` gây `ConcurrentCheckpointError` giả | Kiểm tra chặt schema lồng nhau v2 (`revision >= 0`, `path/sha256/size` hợp lệ) và cách ly bằng `os.replace` sang `checkpoint.json.corrupt.*` | `test_r06` + `review_checks --mode adversarial` |
| **R07** | P2 | Xóa `chuyen_chuong.wav` vẫn nối `_chime_48k.wav` cũ | Namespace chuông theo content hash `_chime_<sha12>.wav`, xóa `_chime_48k.wav` cũ, không nối chuông khi file nguồn đã xóa | `test_r07` + `review_checks --mode adversarial` |
| **R08** | P2 | `24× make_silence_wav` chậm 16.2× (`1.1255s`, 24 `ffprobe`) | `_validate_wav_stream` dùng chung + `write_pcm16_wav_atomic` + `fast_wav_duration` (`0 ffprobe`), trung vị còn **`0.0310s`** (nhanh hơn 36.3× so với `67a1ad7`, nhanh hơn 2.24× so với trước S1A) | `test_r08` + `review_checks --mode performance` |

---

## 2. Phân tích Root Cause, Phản biện & Giải pháp chi tiết

### R01 (P0) — Mất cập nhật checkpoint khi ghi đồng thời & bỏ qua khóa ghi ở Notebook
- **Root Cause thực sự:**
  1. Cell 3 của `NB01`, `NB02`, `NB03` chỉ gọi `CKPT = JobCheckpoint(JOB_DIR)` mà không tạo/giữ `JobWriterLock(JOB_DIR)`.
  2. `JobCheckpoint._save()` đọc `_read_disk_revision()` **trước** khi ghi file tạm và gọi `os.replace()`, tạo cửa sổ TOCTOU: 2 luồng/tiến trình đọc cùng `disk_rev == 0` rồi ghi đè lẫn nhau và đều trả về thành công.
- **Đánh giá & lựa chọn thiết kế:**
  - Dùng khóa 2 tầng rõ ràng thay vì chỉ dựa vào `os.replace`:
    - **Tầng phiên (Job-level single-writer):** `JobWriterLock` (`.job.lock` dùng `os.O_CREAT | os.O_EXCL`, **không dùng TTL tự thu hồi**). Tích hợp thẳng vào `JobCheckpoint(..., claim_writer=True, force_unlock=FORCE_UNLOCK_JOB)` và kích hoạt tại Cell 3 của cả 3 notebook (tự nhả khóa cũ cùng `globals()` khi người dùng chạy lại Cell 3 trong cùng phiên, đăng ký `atexit` khi thoát phiên bình thường). Nếu phiên cũ crash còn kẹt `.job.lock`, mặc định vẫn chặn và chỉ mở khóa khi người dùng chủ động bật `FORCE_UNLOCK_JOB = True` (hoặc gọi `JobWriterLock.clear_stale_lock(..., confirm=True)`).
    - **Tầng commit (`_checkpoint_commit_lock`):** Bao trọn toàn bộ critical section `_assert_writer_authorized() → _read_disk_revision() → so sánh revision → ghi tmp + fsync → os.replace()` bằng khóa nội tiến trình (`threading.Lock` theo đường dẫn chuẩn hóa) kết hợp khóa file mức HĐH (`msvcrt.locking` trên Windows / `fcntl.flock` trên POSIX) trên `.checkpoint.json.commit.lock`. Khóa OS tự động được kernel giải phóng nếu tiến trình chết đột ngột (không sinh stale lock).
    - **Phòng vệ chiều sâu:** Ngay cả khi một caller khởi tạo `JobCheckpoint(job_dir)` trực tiếp (không qua Cell 3), `_assert_writer_authorized()` vẫn từ chối ghi (`JobLockedError`) nếu `.job.lock` đang thuộc writer khác.

### R02 (P0) — Cache bản dịch & lồng tiếng NB01 không kiểm tra nguồn/transcript
- **Root Cause thực sự:**
  - `NB01` Cell 4 cập nhật `step1_transcript_zh.json` khi thay `input.mp4`, nhưng Cell 5 (`dub_vi`) chỉ băm `round(src_dur, 3)` và `translated*.srt` mà bỏ qua hash của `step1_transcript_zh.json`. Khi thay video nguồn cùng thời lượng có lời thoại khác (`仓库` → `机场`), `dub_fp` giữ nguyên → Cell 5 cache hit dub cũ và Cell 6 dựng MP4 ghép nhầm tiếng cũ vào hình mới.
- **Phản biện giải pháp:**
  - Nếu chỉ đưa `src_video_sha256` vào `dub_fp`, mỗi lần thay bản encode hình ảnh sạch hơn (cùng lời thoại) sẽ ép chạy lại TTS không cần thiết.
  - Giải pháp chính xác hơn là **theo dõi lineage theo `transcript_sha256` + `asr_source_sha256`**:
    - Cell 4 lưu `asr_source_sha256` và `active_transcript_sha256` vào metadata checkpoint (ghi nguyên tử `step1_transcript_zh.json` và `.srt`).
    - Cell 5 gọi `check_remake_translation_lineage()` ([gpt_bridge.py](file:///c:/AI-CONTENT/colab_factory/studio_core/gpt_bridge.py)): nếu `input.mp4` đổi sau ASR chưa chạy lại Bước 1, HOẶC `step1_transcript_zh.json` đã đổi so với `dub_lineage["transcript_sha256"]` trong khi `translated*.srt` vẫn giữ nguyên bản cũ → **chặn ngay bằng `StaleTranslationError`** (trừ khi người dùng chủ động bật `CONFIRM_REBIND_TRANSLATION = True`). Đồng thời đưa `transcript_sha256` vào `dub_fp`.
    - Cell 6 gọi `verify_remake_dub_lineage()` trước khi mix/render → chặn cả trường hợp nhảy cóc Bước 2 sang thẳng Bước 3 sau khi chạy Bước 1 cho video mới.
    - Khi thay video nguồn chỉ đổi hình ảnh và ASR cho ra **cùng transcript**, `dub_fp` vẫn cache hit (**0 lần TTS**), còn Bước 3 tự render lại hình mới.

### R03 (P0) — WAV trung gian bị cắt đuôi / hỏng vẫn được tái sử dụng
- **Root Cause thực sự:**
  - `VieNeuEngine.synth_batch_to_files()` chỉ kiểm tra `out_path.stat().st_size > 1000` và ghi thẳng bằng `sf.write()` không staging; các notebook `NB02`/`NB03` chỉ kiểm tra `if not fx_p.exists()`; và các mock TTS (`ProbeTTS`, `CountingMockTTS`) cũng bỏ qua theo `st_size > 1000`. Do đó file WAV 12.500 byte bị cắt đuôi (nhưng > 1.000 byte) bị coi là hợp lệ và tái sử dụng, cắt ngắn âm thanh đầu ra từ `0.889s` xuống `0.13s`.
- **Giải pháp:**
  - Bổ sung [prepare_verified_wav_cache() và record_verified_wav_cache()](file:///c:/AI-CONTENT/colab_factory/studio_core/tts_vieneu.py) dùng `validate_media(..., kind="wav", use_ffprobe=False)` kết hợp file manifest nguyên tử `chunks_manifest.json` / `fx_manifest.json` / `chapters_manifest.json` lưu `{size, sha256}`.
  - Trước khi TTS hoặc FX chạy ở `NB01` Cell 5, `NB02` Cell 6, `NB03` Cell 5: mọi chunk bị cắt đuôi, hỏng header hoặc bị sửa byte cùng kích thước đều bị **xóa ngay trước bước tổng hợp** → cả `VieNeuEngine` thật lẫn mọi mock TTS đều bắt buộc tạo lại. Khi một `raw` chunk phải tạo lại, `fx` chunk tương ứng cũng được tạo lại.
  - Bên trong `VieNeuEngine.synth_batch_to_files()`: kiểm tra `validate_media(..., use_ffprobe=False)` thay cho `st_size > 1000` và ghi qua `staged_output(..., kind="wav", use_ffprobe=False)`. `apply_voice_fx`, `fit_audio_to_slot`, `concat_wavs` đều xác thực WAV đầu vào trước khi xử lý.

### R04 (P0) — MP4 `+faststart` bị cắt đuôi / hỏng payload vượt qua validation mặc định
- **Root Cause thực sự:**
  - `validate_media(..., kind="mp4")` mặc định `full_decode=False` chỉ gọi `ffprobe -show_streams -show_format`. Do `-movflags +faststart` đặt box `moov` ở đầu file, MP4 bị cắt mất 22% cuối `mdat` (hoặc hỏng byte ở cuối `mdat`) vẫn khiến `ffprobe` trả exit `0`, vượt qua `staged_output()` và ghi đè hỏng bản master hợp lệ.
- **Thực nghiệm lựa chọn chiến lược (đo trên Windows / FFmpeg 8.0.1):**

| Kiểm tra | `good_2.4s` | `trunc_78pct` | `corrupt_tail` (cùng size) | `corrupt_mid` (cùng size) | `good_60s_720p` (49 MB) |
|---|---:|---|---|---|---:|
| `box_walk` (Python) | `0.11 ms` (PASS) | **BẮT** (`mdat > EOF`) | lọt | lọt | `0.13 ms` (PASS) |
| `ffprobe_meta` | `46.5 ms` (PASS) | lọt (rc=0) | lọt (rc=0) | lọt (rc=0) | `50.8 ms` (PASS) |
| `demux_copy` (`-c copy`) | `42.4 ms` (PASS) | **BẮT** (rc≠0) | lọt (rc=0) | **BẮT** (stderr H.264) | `69.0 ms` (PASS) |
| `tail_decode` (`-sseof -3`) | `76.0 ms` (PASS) | **BẮT** (rc≠0) | **BẮT** (rc≠0) | **BẮT** (rc≠0) | `121.6 ms` (PASS) |
| `full_decode` | `66.1 ms` (PASS) | **BẮT** (rc≠0) | **BẮT** (rc≠0) | **BẮT** (rc≠0) | `583.1 ms` (PASS) |

- **Giải pháp chọn (bật MẶC ĐỊNH trong `validate_media(..., kind="mp4")` và `staged_output(..., kind="mp4")`):**
  1. `_validate_mp4_boxes(p)`: duyệt top-level ISO-BMFF boxes (`ftyp`, `moov`, `mdat`), bắt ngay mọi file cắt đuôi trong `<1 ms` không cần gọi FFmpeg.
  2. `probe_media(p, strict=True)`: kiểm tra stream video/audio, độ phân giải và `duration > 0`.
  3. **Kiểm tra giải mã/gói tin mặc định:**
     - Nếu `full_decode=True` hoặc `duration <= 30.0s`: chạy full decode (`ffmpeg -v error -xerror -i <p> -f null -`) — ~66 ms cho clip ngắn, bắt 100% lỗi toàn file.
     - Nếu `duration > 30.0s`: chạy `demux_copy` (`-c copy -f null -`, kiểm `returncode != 0 or stderr.strip()`) + `tail_decode` (`-sseof -5 -i <p> -f null -`) — chi phí thực đo trên video 35s chỉ **`0.193s` (`A_still` 1 fps) / `0.251s` (`A_wave` 24 fps)** và chặn được cả cắt đuôi 78% lẫn hỏng payload cuối cùng kích thước, tránh tốn hàng chục giây full decode trên video audiobook 1–3 giờ.

### R05 (P1) — NB02 nhận nhầm ảnh fallback v1 là ảnh thủ công & sửa headline gọi lại SDXL
- **Root Cause:** Cell 7 coi mọi file không khớp `generated_scene_hashes` (rỗng sau migrate v1) là ảnh thủ công, đồng thời gộp `THUMB_HEADLINE`/`THUMB_BADGE` chung fingerprint với bước sinh ảnh SDXL.
- **Giải pháp:**
  - Thêm [is_default_fallback_image()](file:///c:/AI-CONTENT/colab_factory/studio_core/image_gen.py) so sánh SHA-256 + fallback so khớp từng pixel (`ImageChops.difference`) với ảnh `create_fallback_dark_bg()` chuẩn → phân biệt chính xác ảnh fallback cũ (kể cả v1) vs ảnh thủ công người dùng tự đưa vào.
  - Tách Cell 7 thành 2 bước checkpoint: `scene_images` (`scene_fp` không chứa `THUMB_HEADLINE`/`THUMB_BADGE`) và `images_and_thumb` (`img_fp` phụ thuộc `scene_fp` + tiêu đề/badge/nền thumbnail). Sửa headline chỉ chạy Pillow (~50 ms, **0 lần SDXL**).
  - Lưu `scene_provenance` (`origin`, `sha256`, `prompt`, `seed`) ngay sau **từng cảnh** sinh xong để phục hồi an toàn nếu bị ngắt giữa lô SDXL.

### R06 (P1) — Checkpoint v2 lỗi schema lồng nhau (`path: null`) & `revision: -1`
- **Root Cause:** `_is_valid_shape()` không kiểm tra trường con trong `outputs[]` và không chặn `revision < 0`; `_load()` chỉ ép `rev = 0` trong RAM mà không dọn file hỏng trên đĩa nên `_read_disk_revision()` vẫn đọc `-1` gây `ConcurrentCheckpointError`.
- **Giải pháp:** Bổ sung `_is_valid_v2_state()` kiểm tra chặt `revision` (`int >= 0`, không phải `bool`) và từng mục `outputs[]` (`path` chuỗi không rỗng, `sha256` chuỗi, `size` nguyên không âm). File v2 hỏng được cách ly bằng `os.replace` sang `checkpoint.json.corrupt.<ts>_<id>` để đĩa sạch và khởi tạo lại sạch từ `revision = 0`. Phòng vệ thêm trong `is_done()` để không bao giờ gọi `Path(None)`.

### R07 (P2) — NB03 xóa/đổi `chuyen_chuong.wav` vẫn dùng `_chime_48k.wav` cũ
- **Root Cause:** Cell 5 ghi chuông vào tên cố định `_chime_48k.wav` và kiểm tra `if chap_wavs and chime_mono.exists()` kể cả khi `chuyen_chuong.wav` không còn tồn tại.
- **Giải pháp:** Xóa `_chime_48k.wav` cũ nếu có; khi `chime_src.exists()` mới đặt tên theo content hash `_chime_<sha12>.wav`, ngược lại đặt `chime_mono = None`. Khi xóa hoặc thay chuông, audio truyện cập nhật đúng ngay lập tức trong khi các chương không đổi vẫn cache hit (0 lần TTS).

### R08 (P2) — Hồi quy hiệu năng 16.2× do gọi thừa `ffprobe` trên file WAV
- **Root Cause:**
  1. `validate_media(..., kind="wav")` gọi cả `_validate_wav_structure()` lẫn `ffprobe` (24 tiến trình `ffprobe` cho 24 lần `make_silence_wav` → `1.1255s`).
  2. Profiling sâu hơn cho thấy sau khi bỏ `ffprobe`, việc đóng file rồi mở lại ngay để đọc trên Windows NTFS vẫn tốn `~0.235s` cho 24 file do chi phí quét on-read khi mở lại file vừa tạo.
- **Giải pháp (KHÔNG làm suy yếu kiểm tra toàn vẹn WAV):**
  1. `validate_media(..., kind="wav", use_ffprobe: bool = False)` mặc định xác thực bằng `_validate_wav_stream` (RIFF/WAVE header, kích thước RIFF, chunk `fmt ` hợp lệ, chunk `data` không vượt EOF và khớp `block_align`, đọc kiểm tra tối đa 1.024 frame cuối), chỉ gọi `ffprobe` khi `use_ffprobe=True` và fallback qua `soundfile.SoundFile` cho biến thể RF64/nén.
  2. `probe_duration()` với file `.wav` dùng `fast_wav_duration()` (`0 ffprobe`, chặt hơn `ffprobe` vì bắt được WAV cắt đuôi).
  3. `make_silence_wav()` dùng `write_pcm16_wav_atomic()` ghi vào file `.staging_*`, gọi `_validate_wav_stream()` kiểm toàn vẹn ngay trên handle đang mở rồi mới đóng và `os.replace` nguyên tử.

---

## 3. Danh sách file thay đổi (`06c3770`)

| File | Vai trò thay đổi |
|---|---|
| [colab_env.py](file:///c:/AI-CONTENT/colab_factory/studio_core/colab_env.py) | `_validate_mp4_boxes`, `_run_mp4_ffmpeg_check` mặc định cho MP4 (`R04`); `_validate_wav_stream`, `write_pcm16_wav_atomic`, `fast_wav_duration`, `use_ffprobe=False` cho WAV (`R08`) |
| [checkpoint.py](file:///c:/AI-CONTENT/colab_factory/studio_core/checkpoint.py) | `_checkpoint_commit_lock` (thread + OS file lock), `claim_writer`/`force_unlock`/`release_lock`, `_assert_writer_authorized`, `JobWriterLock.clear_stale_lock`, `StaleTranslationError` (`R01`, `R02`); `_is_valid_v2_state` & `_quarantine_corrupt_file` (`R06`) |
| [gpt_bridge.py](file:///c:/AI-CONTENT/colab_factory/studio_core/gpt_bridge.py) | `check_remake_translation_lineage`, `verify_remake_dub_lineage`, dọn `PROMPT_DICH_PART_*.txt` cũ (`R02`) |
| [tts_vieneu.py](file:///c:/AI-CONTENT/colab_factory/studio_core/tts_vieneu.py) | `prepare_verified_wav_cache`, `record_verified_wav_cache`, staging & validate chunk trong `VieNeuEngine`/`apply_voice_fx`/`fit_audio_to_slot`/`concat_wavs` (`R03`); `make_silence_wav` dùng `write_pcm16_wav_atomic` (`R08`) |
| [image_gen.py](file:///c:/AI-CONTENT/colab_factory/studio_core/image_gen.py) | `is_default_fallback_image` nhận diện chính xác ảnh fallback mặc định (`R05`) |
| [NB01_China_Video_Remake.ipynb](file:///c:/AI-CONTENT/colab_factory/notebooks/NB01_China_Video_Remake.ipynb) | Cell 3 khóa writer (`R01`); Cell 4/5/6 kiểm lineage transcript (`R02`); Cell 5 verified WAV cache (`R03`) |
| [NB02_Horror_Original_Studio.ipynb](file:///c:/AI-CONTENT/colab_factory/notebooks/NB02_Horror_Original_Studio.ipynb) | Cell 3 khóa writer (`R01`); Cell 6 verified raw+FX WAV cache (`R03`); Cell 7 tách `scene_images` vs `images_and_thumb` + `scene_provenance` + nhận diện fallback (`R05`) |
| [NB03_Audiobook_Story_Factory.ipynb](file:///c:/AI-CONTENT/colab_factory/notebooks/NB03_Audiobook_Story_Factory.ipynb) | Cell 3 khóa writer (`R01`); Cell 5 verified chapter+sub-chunk WAV cache (`R03`) + chime hash namespace (`R07`); Cell 6 nhận diện fallback cover |
| [README_SETUP.md](file:///c:/AI-CONTENT/colab_factory/README_SETUP.md) | Tài liệu hóa khóa writer/khôi phục `FORCE_UNLOCK_JOB`, lineage NB01 (`CONFIRM_REBIND_TRANSLATION`) và kiểm toàn vẹn MP4/WAV |
| [test_p0_remediation.py](file:///c:/AI-CONTENT/colab_factory/tests/test_p0_remediation.py) | 9 bài regression test tự động phủ toàn bộ `R01`–`R08` |

Patch đầy đủ: [p0_remediation.patch](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/p0_remediation.patch).

---

## 4. Kết quả kiểm thử (RED → GREEN & Đối kháng độc lập)

### 4.1 Bộ Regression Tests (`run_regression.py`)
- **Môi trường:** Python `3.11.0`, Windows 10, FFmpeg `8.0.1-full_build`, pytest `9.2.0`.
- **Trước khi sửa (`67a1ad7` — RED proof):** `colab_factory/tests/test_p0_remediation.py` → **9 failed, 0 passed** (`15.22s`), log: [01_before_red_log.txt](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/01_before_red_log.txt).
- **Sau khi sửa (`06c3770` — GREEN proof):** toàn bộ `colab_factory/tests/` → **25 passed, 0 failed** (`59.64s`, gồm toàn bộ 16/16 test S1A/S1B cũ + 9/9 test mới, kiểm tra AST pass trên 15 file `.py` và toàn bộ cell của 3 notebook), log: [02_after_green_log.txt](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/02_after_green_log.txt).

### 4.2 Chạy lại script đối kháng của Agent 2 (`review_checks.py --mode adversarial`)
So sánh trực tiếp [independent_s1ab/adversarial/results.json](file:///c:/AI-CONTENT/verification_evidence/independent_s1ab/adversarial/results.json) (trước sửa) vs [p0_remediation/independent_adversarial_after/results.json](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/independent_adversarial_after/results.json) (sau sửa):

| Case trong `review_checks.py` | Trước sửa (`67a1ad7`) | Sau sửa (`06c3770`) |
|---|---|---|
| `notebook_writers` (`R01`) | `admitted={1:true,2:true,3:true}`, 2 save cùng OK, chỉ còn `["writer_b"]` | Chặn ngay bằng `JobLockedError` khi writer thứ 2 cố chiếm khóa `CN_VIDEO_01` đã bị NB01 Cell 3 khóa (và `test_r01b` xác nhận 1 OK + 1 `ConcurrentCheckpointError`, 0 lost update) |
| `bad_checkpoint` (`R06`) | `TypeError` + `ConcurrentCheckpointError` | `observation: {}` (0 lỗi — cả `invalid_nested_path` và `negative_revision` phục hồi sạch, `summary()` & `mark_done("new")` thành công) |
| `damaged_stage` (`R04`) | MP4 cắt 78% ghi đè master tốt, đánh `done=true` | Bị chặn ngay trong `staged_output(master, kind="mp4")` với `MediaValidationError: Box b'mdat' vượt quá EOF (200971B > 156757B)` — master cũ nguyên vẹn |
| `resume_truncated_chunk` (`R03`) | `resynthesized=0`, `end` tụt `0.889s → 0.13s`, hash dub đổi | `resynthesized=1`, `end` khôi phục đúng `0.889s → 0.889s`, `dub_hash_changed=false`, `checkpoint_done=true` |
| `remake_source_lineage` (`R02`) | Ghép dub "nhà kho" vào video "sân bay", đánh `final_remake=done` | Chặn ngay ở NB01 Cell 5 bằng `StaleTranslationError` |
| `image_resume` (`R05`) | Chỉ sinh `scene_02.png`, giữ fallback `scene_01.png`; đổi headline gọi lại SDXL `["scene_02.png"]` | `first_gpu_generated=["scene_01.png","scene_02.png"]`, `legacy_fallback_retained=false`, `thumbnail_only_edit_generated=[]` (**0 SDXL**), `checkpoint_done=true` |
| `chime_removed` (`R07`) | `wav_still_identical=true`, `chapter2: 5.36s → 5.36s`, `_chime_48k.wav` vẫn tồn tại | `wav_still_identical=false`, `chapter2: 5.36s → 4.96s` (`-0.40s`), `cached_chime_still_used=false` |

---

## 5. So sánh Chất lượng Video/Âm thanh & Hiệu năng Trước/Sau

Nguồn đầy đủ: [03_benchmark_comparison.txt](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/03_benchmark_comparison.txt), [replay_after/results.json](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/replay_after/results.json), [independent_perf_after/results.json](file:///c:/AI-CONTENT/verification_evidence/p0_remediation/independent_perf_after/results.json).

### 5.1 Bảo toàn chất lượng Video & Audio (7 sản phẩm MP4 thực tế qua `--mode replay`)

| Sản phẩm MP4 | Độ phân giải | Thời lượng | LUFS (Pre-S1A / Pre-Fix / Post-P0) | True Peak dBTP | LRA (LU) | Full Decode |
|---|---|---:|---|---:|---:|---|
| `horror` | `1280x720` | `45.46s` | `-13.65 / -13.65 / -13.65` | `-7.27` | `3.90` | `rc=0` (PASS) |
| `compilation` | `1280x720` | `90.94s` | `-13.67 / -13.67 / -13.67` | `-7.27` | `3.90` | `rc=0` (PASS) |
| `remake_9x16` | `1080x1920` | `6.00s` | `-13.82 / -13.82 / -13.82` | `-9.48` | `4.50` | `rc=0` (PASS) |
| `remake_16x9` | `1920x1080` | `6.00s` | `-13.82 / -13.82 / -13.82` | `-9.48` | `4.50` | `rc=0` (PASS) |
| `remake_drift` | `1080x1920` | `16.00s` | `-21.98 / -21.98 / -21.98` | `-14.88` | `0.00` | `rc=0` (PASS) |
| `audiobook_wave` | `1280x720` | `58.79s` | `-15.05 / -15.05 / -15.05` | `-4.01` | `2.50` | `rc=0` (PASS) |
| `audiobook_still` | `1280x720` | `58.78s` | `-15.05 / -15.05 / -15.05` | `-4.01` | `2.50` | `rc=0` (PASS) |

> **Kết luận chất lượng:** Không có bất kỳ sai lệch nào về độ phân giải, thời lượng, âm lượng (LUFS/dBTP/LRA) hay khả năng giải mã trên toàn bộ 7 đầu ra video.

### 5.2 Hiệu năng Microbenchmark (`R08`) & Pipeline toàn trình (`--mode replay`)

| Hạng mục đo | Pre-S1A (`07342e1`) | S1A/S1B trước sửa (`67a1ad7`) | Sau P0 Remediation (`06c3770`) | Nhận xét |
|---|---:|---:|---:|---|
| **`24× make_silence_wav` (median)** | `0.0694s` (`0 ffprobe`) | `1.1255s` (`24 ffprobe`) | **`0.0310s`** (`0 ffprobe`) | **Nhanh hơn 36.3× vs `67a1ad7`**, nhanh hơn 2.24× vs Pre-S1A, vẫn staging nguyên tử + kiểm RIFF/data/tail |
| `warm_hit_on_64mib` (median, 5 lần) | `0.0001s` *(không băm SHA-256)* | `0.0914s` | **`0.0744s`** | Giữ kiểm toàn vẹn SHA-256 đầy đủ |
| `NB01_dub_from_fixture_srt` | `0.647s` | `0.979s` | **`0.310s`** | Giảm 68% wall-time vs `67a1ad7` |
| `NB02_tts_timeline` | `1.323s` | `2.269s` | **`0.877s`** | Giảm 61% wall-time vs `67a1ad7` |
| `NB03_tts_book` | `2.064s` | `2.729s` | **`1.336s`** | Giảm 51% wall-time vs `67a1ad7` |
| `NB02_mix_render` (`45.5s` MP4) | `20.661s` | `21.572s` | **`18.680s`** | RSS `356.0 MiB` (ổn định) |
| `NB02_compilation_compatible` (`90.9s` MP4) | `0.345s` | `0.381s` | **`0.716s`** | `+0.335s` chi phí kiểm box+demux+tail decode `-5s` trên MP4 91s |
| `NB03_mix_render_wave` (`58.8s` MP4) | `20.020s` | `20.783s` | **`14.166s`** | RSS `387.8 MiB` (ổn định) |
| `NB03_mix_render_still` (`58.8s` MP4) | `6.312s` | `7.187s` | **`4.988s`** | RSS `346.7 MiB` (ổn định) |
| `validate_media` nhánh `>30s` (35s `A_still` / `A_wave`) | N/A | lọt file hỏng | **`0.193s` / `0.251s`** | Chặn được cả cắt đuôi 78% lẫn hỏng payload cuối cùng size |

---

## 6. Ranh giới chưa xác minh (`NOT VERIFIED`) & Rủi ro còn tồn tại

Tuân thủ nguyên tắc không tuyên bố vượt quá bằng chứng thực nghiệm, các hạng mục sau **CHƯA ĐƯỢC XÁC MINH** trong đợt sửa này:
1. **`E1` — Google Drive FUSE đa phiên / đồng bộ từ xa:** `JobWriterLock` (`os.O_CREAT | os.O_EXCL`) và `_checkpoint_commit_lock` (`msvcrt`/`fcntl`) mới được kiểm chứng trên **filesystem Windows cục bộ**. Hành vi lock/rename giữa 2 runtime Colab độc lập cùng mount Google Drive FUSE vẫn ở trạng thái **NOT VERIFIED** cho tới khi chạy thực nghiệm `E1` trên Colab thật.
2. **`U01`–`U05` — Môi trường Colab Free T4 / Kaggle GPU & tải thật:** Chưa chạy thực nghiệm trên GPU T4 thật với `h264_nvenc`, `SDXL-Lightning`, `Faster-Whisper`, `VieNeu-TTS v3 Turbo` (preset + voice clone) hay video audiobook 1–3 giờ.
3. **Rủi ro biên trên nhánh MP4 `>30s`:** Với MP4 dài `>30s`, chế độ mặc định chạy `box_walk` + `ffprobe` + `demux -c copy` + `tail_decode -sseof -5` (bắt được cắt đuôi, lỗi container/parser toàn file và hỏng khung hình/audio ở 5 giây cuối). Nếu xảy ra lỗi bit ẩn sâu giữa file không làm hỏng NAL/header parser (chỉ lộ khi decode pixel), chỉ `full_decode=True` mới bắt được — đây là đánh đổi có chủ đích để không tốn nhiều phút decode trên audiobook 1–3 giờ.
4. **Phạm vi đóng băng (không đụng chạm):** Các hạng mục thuộc sóng sau (`S2`, `Q1`, `S3`, `S4`, `R1`) như `blur_bottom`, `alimiter`, `showwaves`, `A_still`, parser EPUB/DSL và nhãn bản quyền hoàn toàn giữ nguyên.

---

## 7. Lệnh bàn giao cho Agent 2 tái kiểm thử độc lập

```powershell
$env:PATH = "C:\Users\Admin\AppData\Local\Microsoft\WinGet\Links;$env:PATH"
$py = "C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe"

# 1. Chạy toàn bộ 25 bài test hồi quy (16 test S1A/S1B + 9 test R01-R08)
& $py colab_factory\tests\run_regression.py -v

# 2. Chạy lại bộ kiểm thử đối kháng, hiệu năng và replay của Agent 2 (vào thư mục mới)
& $py verification_evidence\independent_s1ab\review_checks.py --mode adversarial --output verification_evidence\recheck_adv
& $py verification_evidence\independent_s1ab\review_checks.py --mode performance --output verification_evidence\recheck_perf
& $py verification_evidence\independent_s1ab\review_checks.py --mode replay --output verification_evidence\recheck_replay
```

> **Bàn giao:** Kính chuyển toàn bộ commit `06c3770`, bộ test mới và các bằng chứng trong [verification_evidence/p0_remediation/](file:///c:/AI-CONTENT/verification_evidence/p0_remediation) cho **Agent 2** tiếp tục kiểm thử và đánh giá nghiệm thu độc lập cổng P0 của S1A/S1B.
