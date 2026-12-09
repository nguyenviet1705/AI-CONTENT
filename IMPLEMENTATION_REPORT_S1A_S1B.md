# Báo Cáo Implementation — Đợt P0: `S1A` (B06a) · `S1B` (B01) · `B11a`

**Ngày hoàn thành:** 09/12/2026 (giờ Việt Nam)  
**Người thực hiện:** Agent 1 (Lead Developer) · **Đối tượng review:** Agent 2 (Reviewer độc lập)  
**Phạm vi:** Hai thay đổi P0 đã được duyệt trong [IMPLEMENTATION_PLAN.md](file:///c:/AI-CONTENT/IMPLEMENTATION_PLAN.md) và [IMPROVEMENT_BACKLOG.md](file:///c:/AI-CONTENT/IMPROVEMENT_BACKLOG.md):
- **`S1A` (`B06a` · `A12`, phần `A17`)**: Bảo toàn master MP4/WAV/PNG qua staging theo attempt + xác thực hợp đồng media nghiêm ngặt trước `os.replace`.
- **`S1B` (`B01` · `A01`, `A02`)**: Checkpoint v2 theo stage fingerprint có giữ thứ tự danh sách, xác thực digest/media khi resume, khóa một writer mỗi job (cục bộ), và tích hợp namespace cache tại mọi điểm đọc cache của `NB01`, `NB02`, `NB03`.
- **`B11a`**: Bộ kiểm thử hồi quy CPU 1 lệnh trong `colab_factory/tests/` phủ `T01`, `T02`, `T03` (đỏ trước sửa → xanh sau sửa).

> **Kỷ luật phạm vi:** Không thay đổi các phần thuộc `S2`, `Q1`, `S3`, `S4`, `R1` (không đổi filter `blur_bottom`, `alimiter`, `showwaves`, `A_still`, parser DSL/EPUB hay nhãn bản quyền).

---

## 1. Môi trường thực thi, Revision Git & Lệnh tái lập

| Thông số | Giá trị thực tế |
|---|---|
| **OS** | `Windows-10-10.0.19044-SP0` |
| **Python** | `3.11.0` (`C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe`) |
| **Pytest** | `9.2.0` |
| **FFmpeg / ffprobe** | `ffmpeg version 8.0.1-full_build-www.gyan.dev` (`libx264`, `aac`, `subtitles`, `drawtext`, `loudnorm`, `alimiter`, `sidechaincompress`) |
| **GPU / NVENC** | CPU only (`NVENC: false`) |
| **Baseline commit** | `07342e1` — `chore(baseline): snapshot pre-S1A production files before P0 implementation` |
| **Commit `S1A`** | `076f421` — `feat(S1A): atomic staged output, strict media validation, isolated attempt temp dirs (A12, A17, T01-T02)` · [S1A.patch](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/S1A.patch) |
| **Commit `S1B`** | `0b1ed61` — `feat(S1B): checkpoint v2 ordered fingerprints, artifact digest validation, single-writer lock, notebook cache namespacing (A01, A02, T03)` · [S1B.patch](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/S1B.patch) |

**Lệnh chạy lại toàn bộ bộ test hồi quy (1 lệnh trên Windows / Linux / Colab):**
```powershell
& "C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe" -B "C:\AI-CONTENT\colab_factory\tests\run_regression.py"
```

---

## 2. Bảng trạng thái nghiệm thu (`PASS` / `FAIL` / `NOT VERIFIED`)

| Hạng mục / Ca test | Trạng thái | Bằng chứng |
|---|---|---|
| **`T01` · Bảo toàn master khi kill/lỗi (`NB01`, `NB02`, `NB03`)** | **PASS** | Đỏ trước sửa (`3/3` kill làm hỏng master về 0 byte hoặc sai hash) → Xanh sau sửa (`6/6` test `T01` đạt: kill NB01/02/03, lỗi first-run, kill first-run, lỗi probe, lỗi replace, không để lại `_tmp_clips`/`_tmp_master_voice.wav`). [RED log](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/01_before_red_log.txt) · [S1A GREEN log](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/02_s1a_after_green_log.txt) |
| **`T02` · Hợp đồng media (`WAV`/`PNG`/`MP4`)** | **PASS** | Đỏ trước sửa → Xanh sau sửa: từ chối WAV rác 16 byte, WAV cắt đuôi 4096 byte, PNG cắt cụt 64 byte, MP4 thiếu audio track, MP4 cắt đuôi khi `full_decode=True`; chấp nhận file hợp lệ. [S1A GREEN log](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/02_s1a_after_green_log.txt) |
| **`T03` · Checkpoint v2, fingerprint, single writer & 3 notebook** | **PASS** | Đỏ trước sửa (`7/7` fail) → Xanh sau sửa (`8/8` test `T03` đạt): giữ thứ tự list trong fingerprint, phục hồi JSON sai shape `{"steps": []}`, giữ backup `checkpoint.v1.backup.json`, phát hiện sửa cùng kích thước / xóa sidecar / WAV cắt đuôi, từ chối writer thứ 2 & chống lost update cục bộ, warm hit + invalidation đầy đủ cho `NB01`/`NB02`/`NB03` (gồm cả test PNG fallback cũ không vượt mặt SDXL/seed). [Full 16-test GREEN log](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/03_s1a_s1b_full_green_log.txt) |
| **Đối chiếu chạy lại Audit Harness của Agent 2 (`--mock-tts`)** | **PASS** | `NB01_stale_translation` đổi từ chữ cũ → `"Bản dịch đã đổi."`; `NB02_stale_voice` đổi từ `same_wav=True` → `False`; `parser_checkpoint_edge_cases` bị chặn ngay tại `mark_done` với WAV rác 16 byte; 7/7 MP4 giải mã `-xerror` mã `0`. [Audit rerun log](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/04_audit_harness_rerun_log.txt) · [results.json](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/results.json) |
| **`E1` · Đa phiên trên Google Drive FUSE (`drivefs`)** | **NOT VERIFIED** | Khóa `JobWriterLock` mới kiểm chứng trên filesystem cục bộ Windows. Không công bố hỗ trợ đa phiên đồng thời trên Google Drive trước khi chạy thực nghiệm `E1`. |
| **`U01`–`U05` · Colab Free T4, NVENC, ASR Hoa, SDXL, VieNeu CUDA batch, Job dài** | **NOT VERIFIED** | Ngoài phạm vi môi trường CPU cục bộ của đợt `S1A`/`S1B`; thực hiện ở bước smoke cloud tiếp theo theo kế hoạch. |

---

## 3. Chi tiết cải tiến theo từng nhóm

### Nhóm `S1A` (`B06a` · `A12`, phần `A17`) — Bảo toàn Master & Xác thực Media

1. **Trạng thái trước khi thay đổi:**
   - [video_renderer.py](file:///c:/AI-CONTENT/colab_factory/studio_core/video_renderer.py) và [audio_mixer.py](file:///c:/AI-CONTENT/colab_factory/studio_core/audio_mixer.py) gọi FFmpeg `-y` ghi trực tiếp vào đường dẫn đích `out_mp4` / `out_wav` và dùng tên tạm cố định (`_tmp_clips`, `_tmp_master_voice.wav`).
   - Kết quả chạy đỏ trên baseline (`01_before_red_log.txt`): kill FFmpeg giữa lúc render làm master cũ bị ghi đè về 0 byte (`SHA-256 = e3b0c44298fc...`) ở cả NB01 và NB03, và hỏng nội dung ở NB02 (`64d52708f594...`).
2. **Nguyên nhân gốc rễ:**
   - Thiếu cơ chế staging riêng theo attempt và xác thực media trước khi `os.replace`.
   - `probe_duration()` nuốt lỗi về `0.0` thay vì có hợp đồng `probe_media` / `validate_media` nghiêm ngặt; `run_ffmpeg()` chưa gói lỗi có kiểu.
3. **Giải pháp đã triển khai:**
   - [colab_env.py](file:///c:/AI-CONTENT/colab_factory/studio_core/colab_env.py): thêm `FFmpegExecutionError`, `MediaValidationError`, `probe_media(path, strict=True)`, `validate_media(...)` (kiểm cấu trúc RIFF/data chunk + mẫu cuối WAV chống cắt đuôi, decode ảnh PIL `img.load()`, kiểm video/audio stream MP4 và tùy chọn `full_decode=True` với `ffmpeg -xerror`), context manager `staged_output()` (cùng thư mục đích, cùng suffix, tên `.staging_<stem>_<pid>_<uuid><suffix>`, chỉ `os.replace` sau khi `validate_media` đạt, dọn sạch khi lỗi), và `attempt_temp_dir()` tách hoàn toàn thư mục tạm mỗi attempt. Giữ `timeout_sec=None` mặc định và không thêm retry NVENC mù theo đúng quyết định review của Agent 2.
   - Áp dụng `staged_output()` + `attempt_temp_dir()` qua các entry point thường dùng tại [video_renderer.py](file:///c:/AI-CONTENT/colab_factory/studio_core/video_renderer.py), [audio_mixer.py](file:///c:/AI-CONTENT/colab_factory/studio_core/audio_mixer.py), [tts_vieneu.py](file:///c:/AI-CONTENT/colab_factory/studio_core/tts_vieneu.py), [image_gen.py](file:///c:/AI-CONTENT/colab_factory/studio_core/image_gen.py).
   - *Lưu ý minh bạch:* Không claim giao dịch nguyên tử đa file (mỗi file MP4/WAV được publish nguyên tử độc lập).
4. **Automated tests:** [test_s1a_atomic_master.py](file:///c:/AI-CONTENT/colab_factory/tests/test_s1a_atomic_master.py) (`8` ca test cho `T01` và `T02`).
5. **Kết quả sau sửa:** `8 passed in 17.41s` ([02_s1a_after_green_log.txt](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/02_s1a_after_green_log.txt)).

---

### Nhóm `S1B` (`B01` · `A01`, `A02`) — Checkpoint v2, Fingerprint & Cache Namespace

1. **Trạng thái trước khi thay đổi:**
   - [checkpoint.py](file:///c:/AI-CONTENT/colab_factory/studio_core/checkpoint.py) chỉ kiểm tra `status == "done"` và `st_size > 0`; không có `schema_version`, không hash đầu vào/cấu hình/đầu ra, ghi qua file tạm cố định `.json.tmp` và không phát hiện xung đột revision giữa 2 instance.
   - 3 notebook lưu chunk theo chỉ số (`line_0000_raw.wav`, `ev0000_00_fx.wav`, `chapter_001.wav`) và ảnh theo tên cố định (`scenes/scene_01.png`), nên khi sửa đầu vào hoặc đổi voice/speed/seed, file cũ đi vòng qua checkpoint.
   - Kết quả chạy đỏ trên baseline (`01_before_red_log.txt`): cả `7` ca test `T03` đều FAIL; `audit_evidence/fixture/results.json` ghi nhận `NB01_stale_translation` giữ câu cũ, `NB02_stale_voice` giữ nguyên WAV cũ (`same_wav_after_script_edit=True`), `invalid_media_marked_done=True`, mất `writer_a`, và `AttributeError` với `{"steps": []}`.
2. **Nguyên nhân gốc rễ:**
   - Thiếu stage fingerprint có bảo toàn thứ tự danh sách, thiếu xác thực artifact + SHA-256 digest trên `mark_done`/`is_done`, thiếu cơ chế phát hiện ghi đồng thời, và chưa namespace hóa cache trung gian theo fingerprint.
3. **Giải pháp đã triển khai:**
   - [checkpoint.py](file:///c:/AI-CONTENT/colab_factory/studio_core/checkpoint.py):
     - `SCHEMA_VERSION = 2` với `compute_fingerprint()` (sort dict keys, **giữ nguyên thứ tự list**), `hash_file()`, `hash_voice_spec()`.
     - `mark_done()` chạy `validate_media()` và ghi `{path (relative), kind, size, sha256}` cho từng output kèm `fingerprint` của stage.
     - `is_done()` yêu cầu khớp `status == "done"`, khớp `fingerprint`, đủ toàn bộ file đã ghi lẫn `verify_files`, khớp `size` + `sha256` (bắt sửa cùng kích thước và hỏng cuối file) và qua `validate_media()`.
     - Xử lý an toàn file JSON hỏng/sai shape (sao lưu `checkpoint.json.corrupt.<ts>` và khởi tạo mới) và checkpoint legacy v1 (giữ `checkpoint.v1.backup.json` để phục hồi, đánh dấu mọi bước cũ `needs_reverify`).
     - Chống mất cập nhật & đơn writer cục bộ: `JobWriterLock` (`O_CREAT|O_EXCL`, **không TTL tự thu hồi**, từ chối writer thứ 2 bằng `JobLockedError`) + kiểm tra `revision` khi `_save()` (ném `ConcurrentCheckpointError` nếu bản trên đĩa đã bị phiên khác cập nhật) + ghi file tạm riêng `.checkpoint.json.<pid>.<uuid>.tmp` + `os.fsync` + `os.replace`.
   - Tích hợp stage fingerprint + cache namespace trực tiếp vào các điểm đọc cache thực tế trong:
     - [NB01_China_Video_Remake.ipynb](file:///c:/AI-CONTENT/colab_factory/notebooks/NB01_China_Video_Remake.ipynb): `asr_zh`, `dub_vi` (namespace `dub_chunks/<fp[:12]>` + `staged_output` cho `step2_dubbed_voice.wav`), `final_remake`.
     - [NB02_Horror_Original_Studio.ipynb](file:///c:/AI-CONTENT/colab_factory/notebooks/NB02_Horror_Original_Studio.ipynb): `parsed_script.json` ghi `source_sha256`, `tts_and_timeline` (namespace `tts_chunks/<fp[:12]>`), `images_and_thumb` (theo dõi `generated_scene_hashes` phân biệt ảnh generate/fallback cũ với ảnh người dùng tự thả vào để fallback cũ không vượt mặt SDXL/seed), `final_video`.
     - [NB03_Audiobook_Story_Factory.ipynb](file:///c:/AI-CONTENT/colab_factory/notebooks/NB03_Audiobook_Story_Factory.ipynb): `book_tts` (fingerprint toàn bộ chương theo thứ tự + cache chương theo `chapter_<ch_fp[:12]>.wav` có `validate_media`), `final_audiobook` (theo dõi `generated_cover_hash`).
4. **Automated tests:** [test_s1b_checkpoint_resume.py](file:///c:/AI-CONTENT/colab_factory/tests/test_s1b_checkpoint_resume.py) (`8` ca test cho `T03`) + [run_regression.py](file:///c:/AI-CONTENT/colab_factory/tests/run_regression.py).
5. **Kết quả sau sửa:** Toàn bộ `16/16` test (`T01` + `T02` + `T03`) PASSED trong `64.29 s` ([03_s1a_s1b_full_green_log.txt](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/03_s1a_s1b_full_green_log.txt)).

---

## 4. So sánh Trước / Sau & Bằng chứng Video Thử Nghiệm

Chạy lại nguyên văn harness kiểm toán của Agent 2 ([run_audit.py](file:///c:/AI-CONTENT/audit_evidence/run_audit.py) `--mock-tts`) vào thư mục cô lập `verification_evidence/s1a_s1b/audit_rerun/`:

### 4.1. So sánh hành vi lỗi P0 (Trước vs Sau)

| Kịch bản kiểm chứng | Trước thay đổi (`audit_evidence/fixture/results.json`) | Sau `S1A` + `S1B` (`verification_evidence/s1a_s1b/...`) |
|---|---|---|
| Kill FFmpeg giữa render (`NB01`/`NB02`/`NB03`) | Master cũ biến thành **0 byte** (`e3b0c442...`) hoặc hỏng | Master cũ **giữ nguyên SHA-256 100%** & decode lỗi `0` (`T01` PASS cả 3 luồng) |
| Đưa 16 byte rác vào `mark_done("speech", [wav])` | `invalid_media_marked_done = True` | **Từ chối ngay** (`MediaValidationError: Kích thước quá nhỏ (16 bytes)`) |
| 2 `JobCheckpoint` ghi từ cùng snapshot | `lost_update_steps = ['speech', 'writer_b']` (mất `writer_a`) | Ném `ConcurrentCheckpointError`, bảo toàn `writer_a` (`T03` PASS) |
| JSON sai shape `{"steps": []}` | Crash `AttributeError: 'list' object has no attribute 'get'` | Sao lưu `.corrupt.*`, phục hồi sạch, `is_done() == False` (`T03` PASS) |
| `NB01_stale_translation` (sửa `translated_vi.srt`) | Giữ câu cũ `"Tiếng Việt đủ dấu: đêm mưa ở phố cũ."` | Cache miss tự động → xuất câu mới **`"Bản dịch đã đổi."`** |
| `NB02_stale_voice` (sửa kịch bản) | `same_wav_after_script_edit = True` | Cache miss tự động → **`same_wav_after_script_edit = False`** |
| `NB03` đổi thứ tự Chương 1 ↔ Chương 2 | Không phát hiện / tái dùng `chapter_001.wav` cũ | Cache miss tự động → timeline mới bắt đầu bằng `Chương 2` (`T03` PASS) |

### 4.2. Sản phẩm MP4 thử nghiệm sau `S1A` + `S1B` (đối chiếu không hồi quy chất lượng)

Toàn bộ 7 MP4 kết xuất từ harness đều vượt qua `ffprobe` và full decode `ffmpeg -v error -xerror -f null -` với mã thoát `0`:

| Mẫu MP4 | Decode `-xerror` | Video / Audio (s) *(Trước)* | LUFS-I *(Trước)* | dBTP | File bằng chứng |
|---|---:|---|---:|---:|---|
| `remake_9x16` | `0` (OK) | `6.000 / 6.000` *(6.000 / 6.000)* | `-13.82` *(-13.81)* | `-9.48` | [CN_VIDEO_01_REMAKE_MODE_A_9x16.mp4](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/workspace/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_9x16.mp4) |
| `remake_16x9` | `0` (OK) | `6.000 / 6.000` *(6.000 / 6.000)* | `-13.82` *(-13.81)* | `-9.48` | [CN_VIDEO_01_REMAKE_MODE_A_16x9.mp4](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/workspace/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_16x9.mp4) |
| `horror` | `0` (OK) | `45.458 / 45.440` *(45.458 / 45.440)* | `-13.65` *(-13.65)* | `-7.27` | [EP001_HORROR_MASTER.mp4](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/workspace/jobs/02_horror/EP001/EP001_HORROR_MASTER.mp4) |
| `compilation` | `0` (OK) | `90.916 / 90.919` *(90.916 / 90.919)* | `-13.67` *(-13.66)* | `-7.27` | [compilation.mp4](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/workspace/jobs/02_horror/EP001/compilation.mp4) |
| `audiobook_wave` | `0` (OK) | `58.791 / 58.784` *(58.791 / 58.784)* | `-15.05` *(-15.05)* | `-4.01` | [AUDIOBOOK_wave.mp4](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/workspace/jobs/03_audiobook/TRUYEN_01/AUDIOBOOK_wave.mp4) |
| `audiobook_still` | `0` (OK) | `58.000 / 58.784` *(58.000 / 58.784)* | `-15.05` *(-15.05)* | `-4.01` | [TRUYEN_01_AUDIOBOOK.mp4](file:///c:/AI-CONTENT/verification_evidence/s1a_s1b/audit_rerun/workspace/jobs/03_audiobook/TRUYEN_01/TRUYEN_01_AUDIOBOOK.mp4) |

---

## 5. Tài liệu đã cập nhật & Điểm chờ review của Agent 2

- Đã cập nhật mục 4 trong [README_SETUP.md](file:///c:/AI-CONTENT/colab_factory/README_SETUP.md) mô tả cơ chế Checkpoint v2, staging bảo toàn master, quy tắc một writer mỗi job (nêu rõ phạm vi Drive chờ `E1`) và lệnh chạy `run_regression.py`.
- **Đề xuất bước kế tiếp sau khi Agent 2 kiểm tra độc lập và xác nhận `S1A`/`S1B`:**
  1. Triển khai **`S2` (Pilot Horror: `A07`, `A08`, `A10`, `A14`, `A16`) + `Q1` (đo LUFS-I/dBTP hậu AAC read-only: `A06`)** kèm bộ test `T04`, `T05`, `T06`, `T09`.
  2. Chạy smoke sớm `U01`/`E1` ngay khi có phiên Google Colab Free T4 + Google Drive mount.
