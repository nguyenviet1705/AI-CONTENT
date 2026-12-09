# 03 — Brand Kit & Hồ Sơ Quyền Tài Sản (Duyệt 1 Lần Dùng Cả Mùa)

> Mọi tài sản nằm trong bảng dưới đây đã được chuẩn hóa để dùng chung cho 3 luồng trên Google Colab mà **không phải kiểm tra lại ở từng tập**. Nếu tập nào dùng thêm tài sản ngoài danh sách này, bắt buộc ghi rõ ở phần *Ngoại lệ* trong `brief_and_script.md`.

---

## 1. Tài sản hệ thống & Công cụ cốt lõi

| Loại tài sản | Tên / Nguồn | Giấy phép & Phạm vi thương mại | Ghi chú vận hành |
|---|---|---|---|
| **Giọng đọc TTS** | `VieNeu-TTS v3 Turbo` (`vieneu` v3.8.6) | Apache-2.0 (mã nguồn mở, dùng thương mại) | Khuyến nghị clone **giọng thật của chính bạn** (thu mẫu 6–8s) để tránh trùng giọng đại trà và không vi phạm quyền giọng người khác. |
| **Font chữ** | `BeVietnamPro` (NB01), `PlayfairDisplay-Bold` & `Spectral-Bold` (NB02), `Lora-Bold` (NB03) | SIL Open Font License (OFL 1.1) | Hỗ trợ 100% dấu tiếng Việt cho tên kênh góc video, Thumbnail & phụ đề `.ass`. |
| **Tạo ảnh minh họa** | `SDXL-Lightning` (ByteDance / Stability) hoặc ảnh người dùng tự tải vào `scenes/` | Open weights / Ảnh tự sở hữu | Hỗ trợ 3 chế độ trên `NB02`: AI SDXL / Ảnh tự tải / Nền tối 0 GPU. |
| **Kho âm thanh 35 file + AI SFX** | `studio_core/starter_audio.py` (35 file tự tổng hợp) + `sfx_ai_gen.py` (`AudioLDM` 0đ trên T4) | 100% tự tạo (Original — không dính Content ID) | Gồm **4 bản nhạc kinh dị**, **4 ambience**, **24 SFX kinh dị đủ bối cảnh** (phòng trọ, bệnh viện, rừng núi, cao trào) + tự sinh SFX riêng qua `[SFX: ten | mô tả tiếng Anh]`. |

### Danh sách 24 SFX kinh dị có sẵn ngay (dùng bằng `[SFX: ten]`)
- **Nhà / Phòng trọ / Cửa:** `go_cua`, `cua_keo_ket`, `tieng_rac`, `khoa_cua_lach_cach`, `quat_tran_keu`, `nuoc_nho_giot`, `den_tat_bup`
- **Chuyển động / Sự hiện diện:** `buoc_chan`, `go_bon_nhip`, `tieng_keo_le`, `tieng_cao_tuong`, `kim_loai_roi`, `tieng_tho`, `nhip_tim`
- **Cao trào điện ảnh:** `riser_cang`, `boom_impact`, `stinger_giat`, `sub_drop`, `static_glitch`, `chuong_dien_thoai_rung`
- **Bệnh viện / Đêm khuya:** `may_nhip_tim_bip`, `gio_rit_khe_cua`, `sam_xa`, `dong_ho_tich_tac`

### 4 bản nhạc nền kinh dị có sẵn (`assets/music/horror/`)
1. `starter_heavy_horror_drone.wav` — Phòng trọ đêm nặng đô (sub-bass 41Hz + tritone)
2. `starter_horror_tension_pulse.wav` — Sinh tồn truy đuổi (mạch trầm 54 BPM dồn dập)
3. `starter_horror_ghost_piano.wav` — Tâm linh ám ảnh (piano tối lẻ nốt vang rộng)
4. `starter_dark_drone.wav` — Không khí tối cổ điển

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

## 4. Chính sách tách kênh bắt buộc (3 tên kênh xuyên suốt trong `config/presets.yaml`)
- **Kênh A — `ĐÊM LẠNH` (`PlayfairDisplay-Bold`):** Chỉ đăng **Luồng 2 (`NB02` — Truyện kinh dị nguyên bản)**. Không bao giờ trộn video reup/remake vào kênh này.
- **Kênh B — `PHIM GỌN` (`BeVietnamPro-Bold`):** Đăng **Luồng 1 (`NB01` — Video Trung Quốc remake Chế độ A)**.
- **Kênh C — `TRẠM ĐÊM` (`Lora-Bold`):** Đăng **Luồng 3 (`NB03` — Truyện Audio dài nghe đêm)**.
