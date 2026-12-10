# Hướng Dẫn Thiết Lập Nhanh (5 Phút) — Hệ Thống 3 Nhà Máy Google Colab

Hệ thống này được thiết kế tối ưu cho **Google Colab Free (GPU T4 16GB / RAM 12.7GB)** + **ChatGPT Web (0đ)** + **VieNeu-TTS v3 Turbo (48 kHz, miễn phí, hỗ trợ Clone giọng)**.

---

## 1. Bước cài đặt 1 lần duy nhất lên Google Drive

1. Mở [Google Drive](https://drive.google.com/) và tạo 1 thư mục gốc tên đúng là:
   ```text
   MyDrive/AI_CONTENT_STUDIO
   ```
2. Tải lên (upload) toàn bộ **2 thư mục** sau từ máy tính `c:\AI-CONTENT\` vào trong `MyDrive/AI_CONTENT_STUDIO/`:
   - `c:\AI-CONTENT\studio\` → `MyDrive/AI_CONTENT_STUDIO/studio/`
   - `c:\AI-CONTENT\colab_factory\` → `MyDrive/AI_CONTENT_STUDIO/colab_factory/`
   *(Font `BeVietnamPro-Bold.ttf` & `BeVietnamPro-Regular.ttf` tiếng Việt đã được đóng gói sẵn trong `colab_factory/assets/fonts/`!)*
3. Sau khi upload xong, mở trực tiếp từng file Notebook bằng **Google Colaboratory** (chuột phải vào file `.ipynb` trên Drive → *Mở bằng → Google Colaboratory*):
   - **Ưu tiên #1 (Kinh dị nguyên bản):** `notebooks/NB02_Horror_Original_Studio.ipynb`
   - **Ưu tiên #2 (Remake Video TQ — Chế độ A):** `notebooks/NB01_China_Video_Remake.ipynb`
   - **Ưu tiên #3 (Audio truyện bình thường):** `notebooks/NB03_Audiobook_Story_Factory.ipynb`
4. Trong mỗi Notebook trên Colab, luôn chọn **Runtime → Change runtime type → T4 GPU** trước khi bấm chạy.

### Lồng tiếng đa nhân vật trong NB01

Bật `MULTI_SPEAKER_MODE` và giữ `USE_NEMOTRON_DIARIZATION` ở trạng thái bật. Bước 1 chạy Nemotron-3 trên CPU để gán mã người nói riêng cho từng video, tối đa 8 người mỗi lượt phân tích. Lần đầu, NB01 lấy model GGUF từ `Nemotron-3-Diarization/` ở thư mục gốc nếu đã có bản đúng phiên bản, hoặc tự tải bản NVIDIA vào `assets/models/nemotron3/`. Gói NeMo Speech cho Colab Linux x86-64 cũng tự tải, riêng với môi trường Python đang dùng cho Whisper và VieNeu.

Chọn giọng cho `[NAM_TRE]`, `[NU_TRE]`, `[NAM_GIA]`, `[NU_GIA]` trên form hoặc dùng thẻ đầu SRT như `[CAST_NU_GIA: Thục Đoan]`. Gửi các prompt của cùng video trong cùng cuộc trò chuyện ChatGPT để giữ bảng vai. Lưu nội dung bên trong khối SRT vào file dịch. Dùng dòng **Cần nghe lại** của ChatGPT để đối chiếu các câu chưa rõ người nói với video gốc.

---

## 2. Về Kho Nhạc Nền & SFX Sạch (Khi bạn chưa có sẵn)

- **Chạy được NGAY từ Ngày 1:** Chỉ cần giữ mặc định `AUTO_GENERATE_STARTER_AUDIO = True` ở **Bước 0**. Colab sẽ tự tổng hợp bộ âm thanh sạch 100% (không bao giờ dính Content ID) gồm: nhạc nền kinh dị tối, nhạc nền remake, nhạc ngủ audiobook, tiếng mưa đêm, tiếng đèn huỳnh quang rè, gió đêm, gõ cửa, bước chân, nhịp tim, boom impact, nhiễu radio và chuông chuyển chương!
- **Nâng cấp nhạc thật chất lượng cao (làm 1 lần trong 20 phút):** Làm theo bảng từ khóa trong [03_brand_kit_rights.md](file:///c:/AI-CONTENT/studio/03_brand_kit_rights.md) để tải nhạc miễn phí (lọc *Không cần ghi công*) từ **YouTube Audio Library** hoặc **Pixabay** thả vào đúng các thư mục trên Drive:
  - `/assets/music/horror/` (nhạc kinh dị không lời)
  - `/assets/music/remake/` (nhạc nền kể chuyện/review)
  - `/assets/music/audiobook/` (nhạc nhẹ nghe đêm)
  - `/assets/ambience/` (`mua_dem.wav`, `den_re.wav`, `gio_dem.wav`)
  - `/assets/sfx/` (`go_cua.wav`, `buoc_chan.wav`, `nhip_tim.wav`, `boom_impact.wav`, `static_glitch.wav`, `cua_keo_ket.wav`, `chuyen_chuong.wav`)
  - Hệ thống sẽ **tự động ưu tiên nhạc bạn tải về** thay cho file starter!

---

## 3. Bí kíp Clone Giọng Thật (Độc quyền cho kênh, tránh giọng AI đại trà)

1. Dùng điện thoại ghi âm chính giọng của bạn đọc chậm, rõ, tự nhiên trong **6–8 giây** ở chỗ ít tiếng vang (gần rèm vải hoặc tủ quần áo).
2. Lưu thành file `giong_cua_toi.wav` và thả vào `/MyDrive/AI_CONTENT_STUDIO/assets/voice_samples/`.
3. Trong ô `NARRATOR_VOICE` của bất kỳ Notebook nào, gõ đúng `giong_cua_toi.wav` → `VieNeu-TTS v3 Turbo` sẽ tự lọc ồn và đọc toàn bộ kịch bản bằng chính chất giọng của bạn!

---

## 4. Mẹo sống sót mượt mà trên Google Colab Free

1. **Rớt mạng / hết phiên Colab không mất công (Checkpoint v2 & bảo toàn master):**
   - Mọi bước (ASR, TTS, ảnh POV, trộn âm, dựng MP4) ghi `checkpoint.json` (schema v2) kèm **fingerprint SHA-256** đầu vào + cấu hình và xác thực media trước khi publish. Khi bạn sửa kịch bản, bản dịch, giọng, tốc độ hoặc seed, hệ thống tự động nhận biết để chạy lại đúng phần bị ảnh hưởng; nếu giữ nguyên đầu vào, lần chạy lại sẽ cache hit.
   - Các file MP4/WAV được dựng vào file `.staging_*` riêng theo attempt, kiểm toàn vẹn container/stream (`ISO-BMFF box-walk + ffprobe + decode/demux` cho MP4; `RIFF/data + soundfile` cho WAV + manifest SHA-256 cho chunk trung gian) trước khi `os.replace` nên lỗi, cắt đuôi file hoặc ngắt FFmpeg giữa chừng **không ghi đè hỏng bản master cũ**.
   - **Quy tắc một writer mỗi job:** Cả 3 notebook tự động giữ khóa `.job.lock` ở cell cấu hình để chặn phiên ghi thứ hai trên cùng `JOB_DIR` (đã kiểm thử cục bộ; đa phiên trên Google Drive FUSE chưa được xác minh cho tới thực nghiệm E1). Nếu phiên trước bị crash/ngắt đột ngột còn kẹt `.job.lock`, hãy xác nhận phiên cũ đã dừng hẳn rồi bật `FORCE_UNLOCK_JOB = True` 1 lần (hệ thống không tự thu hồi khóa theo TTL). Nếu muốn chạy song song, hãy đặt `JOB_NAME` / `EPISODE_ID` / `BOOK_JOB_NAME` khác nhau.
   - **An toàn thay video nguồn NB01 Remake:** Khi đổi `input.mp4` làm thay đổi transcript ASR (`step1_transcript_zh.json`), Bước 2 & Bước 3 tự động chặn nếu `translated_vi.srt` vẫn là bản dịch cũ (`StaleTranslationError`). Hãy cập nhật bản dịch mới từ `prompts_for_gpt` (hoặc bật `CONFIRM_REBIND_TRANSLATION = True` nếu cố ý ghép lại).
   - Kiểm thử hồi quy nhanh (CPU): chạy `python -B colab_factory/tests/run_regression.py`.
2. **Khi Colab Free báo hết quota GPU trong ngày:**
   - **Dự phòng #1 (Miễn phí 30 giờ GPU/tuần):** Upload `colab_factory` lên **Kaggle Notebook** (bật Accelerator: `GPU T4 x2`). Toàn bộ `studio_core/` đã viết sẵn tự nhận diện môi trường Kaggle!
   - **Dự phòng #2 (Offline ngay trên Windows):** Mở phần mềm [VieNeuTTS.exe](file:///c:/AI-CONTENT/VieNeuTTS/VieNeuTTS/VieNeuTTS.exe) đã có sẵn trong máy để render trước file giọng đọc WAV.
3. **Kỷ luật tách kênh:**
   - **Kênh A:** Chỉ đăng `NB02` (Truyện kinh dị nguyên bản — tài sản kiếm tiền YPP dài hạn).
   - **Kênh B:** Đăng `NB01` (Remake video Trung Quốc — Chế độ A).
   - **Kênh C:** Đăng `NB03` (Video Audio truyện dài).
