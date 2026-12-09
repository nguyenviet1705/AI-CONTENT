# 03 — Brand Kit & Hồ Sơ Quyền Tài Sản (Duyệt 1 Lần Dùng Cả Mùa)

> Mọi tài sản nằm trong bảng dưới đây đã được chuẩn hóa để dùng chung cho 3 luồng trên Google Colab mà **không phải kiểm tra lại ở từng tập**. Nếu tập nào dùng thêm tài sản ngoài danh sách này, bắt buộc ghi rõ ở phần *Ngoại lệ* trong `brief_and_script.md`.

---

## 1. Tài sản hệ thống & Công cụ cốt lõi

| Loại tài sản | Tên / Nguồn | Giấy phép & Phạm vi thương mại | Ghi chú vận hành |
|---|---|---|---|
| **Giọng đọc TTS** | `VieNeu-TTS v3 Turbo` (`vieneu` v3.8.6) | Apache-2.0 (mã nguồn mở, dùng thương mại) | Khuyến nghị clone **giọng thật của chính bạn** (thu mẫu 6–8s) để tránh trùng giọng đại trà và không vi phạm quyền giọng người khác. |
| **Font chữ** | `BeVietnamPro` (Regular / Medium / SemiBold / Bold) | SIL Open Font License (OFL 1.1 — có sẵn trong gói `VieNeuTTS`) | Hỗ trợ dấu tiếng Việt hoàn hảo cho Thumbnail & phụ đề `.ass`. |
| **Tạo ảnh minh họa** | `SDXL-Lightning` (ByteDance / Stability) chạy trên Colab | Open weights (kiểm tra điều khoản thương mại theo phiên bản checkpoint SDXL) | Dùng cho 3–5 ảnh POV tối giản + ảnh bìa truyện. |
| **Âm thanh nền khởi động** | `studio_core/starter_audio.py` (tự tổng hợp bằng NumPy/SciPy) | 100% tự tạo (Original — không dính Content ID) | Tạo sẵn drone tối, tiếng mưa, tiếng đèn rè, tiếng tim đập, tiếng gõ cửa, boom impact để chạy test **ngay lập tức** khi chưa kịp tải kho nhạc. |

---

## 2. Hướng dẫn gom Kho Nhạc Nền & SFX Sạch (Chưa có → Tải 1 lần trong 20 phút)

Vì bạn **chưa có kho nhạc nền**, hãy làm đúng 1 lần theo bảng dưới đây và thả file vào Google Drive tại `/MyDrive/AI_CONTENT_STUDIO/assets/`:

### Nguồn tải an toàn #1 (Ưu tiên cao nhất cho YouTube)
1. **YouTube Audio Library** (`studio.youtube.com` → *Thư viện âm thanh*):
   - **Bắt buộc lọc:** *Loại giấy phép* = **"Không cần ghi công" (Attribution not required)**.
   - Tải định dạng `.mp3` / `.wav`, lưu ảnh chụp màn hình hoặc tên track vào Bảng 3 bên dưới.
   - *Lưu ý:* Nhạc YouTube Audio Library an toàn nhất trên YouTube; nếu đăng thêm TikTok/Facebook Reels, hãy ưu tiên **Pixabay** hoặc **Freesound CC0**.
2. **Pixabay Music & Sound Effects** (`pixabay.com/music/` và `pixabay.com/sound-effects/`):
   - Miễn phí thương mại đa nền tảng (YouTube, TikTok, Facebook).
   - **Cẩn thận:** Chọn các track **không có gắn thẻ Content ID** (hoặc tải file chứng nhận license về lưu cùng thư mục).
3. **Freesound.org** — **CHỈ lọc giấy phép `CC0 (Creative Commons 0)`** cho hiệu ứng SFX ngắn (tiếng cửa, bước chân, mưa, lật trang).

### Danh mục tải mẫu theo đúng tên thư mục mà 3 Colab Notebook tự động nhận diện

| Thư mục trong Google Drive (`/assets/...`) | Từ khóa tìm kiếm trên YouTube Audio Library / Pixabay | Số lượng cần tải |
|---|---|---|
| `music/horror/` | `dark ambient`, `suspense drone`, `eerie horror piano`, `creepy atmosphere` | 5–8 bản (chọn bản nhịp chậm, không có tiếng trống mạnh) |
| `music/remake/` | `cinematic background`, `storytelling ambient`, `tension documentary`, `upbeat vlog no vocals` | 5–8 bản (không lời, tiết tấu gọn) |
| `music/audiobook/` | `lofi chill sleep`, `soft piano night`, `guzheng ambient`, `peaceful meditation` | 5–8 bản (êm dịu, không cao trào bất ngờ) |
| `ambience/` | `light rain night loop` → đặt tên `mua_dem.wav`<br>`fluorescent light hum` → `den_re.wav`<br>`night wind ambient` → `gio_dem.wav` | 3–5 file |
| `sfx/` | `wooden door knock` → `go_cua.wav`<br>`slow footsteps concrete` → `buoc_chan.wav`<br>`slow heartbeat` → `nhip_tim.wav`<br>`cinematic sub bass boom` → `boom_impact.wav`<br>`radio static glitch` → `static_glitch.wav`<br>`page turn soft` → `chuyen_chuong.wav`<br>`door creak` → `cua_keo_ket.wav` | 7–12 file ngắn |

> **Mẹo chống quên:** Nếu chưa kịp tải, chỉ cần bật tùy chọn `AUTO_GENERATE_STARTER_AUDIO = True` trong Colab — hệ thống sẽ tự tổng hợp bộ âm thanh sạch cơ bản vào đúng các đường dẫn trên để chạy thử ngay! Khi bạn tải nhạc/SFX thật vào ghi đè, chất lượng phim sẽ nhảy vọt mà không cần sửa 1 dòng code nào.

---

## 3. Nhật ký các track đã tải về (Điền dần khi bạn tải thêm)

| Đường dẫn trong `/assets/` | Tên gốc & Tác giả | Nguồn | Giấy phép | Ngày tải |
|---|---|---|---|---|
| `music/horror/starter_dark_drone.wav` | Procedural Dark Drone | `starter_audio.py` | Tự tổng hợp (Original) | 2026-12-09 |
| `ambience/mua_dem.wav` | Procedural Rain Ambience | `starter_audio.py` | Tự tổng hợp (Original) | 2026-12-09 |
| *(thêm các track bạn tải từ YouTube Audio Library / Pixabay ở đây)* | | | | |

---

## 4. Chính sách tách kênh bắt buộc
- **Kênh A (Tài sản dài hạn — Nguyên bản):** Chỉ đăng **Luồng 2 (Truyện kinh dị nguyên bản)**. Không bao giờ trộn video reup/remake vào kênh này.
- **Kênh B (Remake / Bình luận / Review — Chế độ A):** Đăng **Luồng 1 (Video Trung Quốc remake sâu, thay nhạc sạch)**.
- **Kênh C (Audio Truyện dài):** Đăng **Luồng 3 (Truyện Audio bình thường)** để thuật toán gom đúng tệp khán giả nghe dài/nghe đêm.
