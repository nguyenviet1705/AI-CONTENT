# 02 — Playbook Sống (Patterns · Ban List · Few-Shot · Specs)

> File này được giữ ngắn gọn (2–5 trang) để **Notebook Colab tự động đọc và chèn vào các Prompt gửi ChatGPT** ở mỗi tập mới. Sau mỗi tập xuất bản, chỉ thêm **1 bài học quan trọng nhất**.

---

## 1. Định vị ngách & Giọng điệu kênh Kinh Dị Nguyên Bản
- **Ngách ưu tiên Tháng 1:** Quy tắc quái đàm bối cảnh đời thường Việt Nam (*Vietnamese Rules Horror*) / Hồ sơ ca trực đêm (*Audio Log / Found Footage*).
- **Thời lượng chuẩn:** 10–15 phút/tập (~1.700–2.200 từ tiếng Việt, đo thời lượng thật sau khi render VieNeu-TTS).
- **Ngôi kể:** Ngôi thứ nhất (`tôi`), đời thường, tiết chế, kể như đang nhớ lại chuyện vừa xảy ra đêm qua.
- **Tuyên bố bắt buộc:** Luôn ghi rõ là **truyện hư cấu sáng tác nguyên bản**, không giả tin tức có thật, không biến tình huống nguy hiểm vật lý (điện, ngập, hóa chất) thành hướng dẫn thực tế.

---

## 2. Khung Beat Sheet chuẩn (10–12 phút)
1. **0:00–0:30 (~80–100 từ) — Hook xác nhận lời hứa tiêu đề:** Vào thẳng biến cố/cảnh báo/vật chứng bất thường (*In Medias Res*). Cấm chào hỏi mở bài dài dòng.
2. **0:30–2:30 (~300–350 từ) — Neo đời thực & Dấu hiệu #1:** 2–3 chi tiết giác quan đời thường ở Việt Nam (mùi ẩm, tiếng quạt trần, ánh đèn huỳnh quang, đồng hồ 2 giờ sáng) → dấu hiệu lệch chuẩn đầu tiên.
3. **2:30–6:00 (~550–650 từ) — Lộ quy luật & Thử nghiệm thất bại:** Nhân vật thử 2 cách giải thích hợp lý ngoài đời nhưng đều gãy → nhận ra quy luật và cái giá phải trả.
4. **6:00–9:30 (~550–650 từ) — Leo thang, Lựa chọn trả giá & Cú ngoặt:** Buộc phải chủ động lựa chọn có hệ quả → tung cú ngoặt hợp lý dựa trên manh mối đã gieo ở Phần 2–3.
5. **9:30–11:30 (~250–350 từ) — Giải quyết & Dư âm mở:** Trả trọn lời hứa tiêu đề, giải quyết xung đột chính, kết bằng 1 chi tiết ám ảnh gọn gàng, tuyệt đối không thuyết giáo.

---

## 3. Thẻ tri thức cốt lõi (v2.1 — Trạng thái: `draft`)

| Knowledge ID | Nguyên tắc | Cách kiểm tra bắt buộc |
|---|---|---|
| **STORY-002** | Mỗi bí ẩn quan trọng cần payoff | Lập bảng Câu hỏi – Manh mối – Lời giải trước khi render. |
| **RULE-001** | Quy luật siêu nhiên nhất quán, có hệ quả | Ghi rõ điều kiện kích hoạt, phạm vi, ngoại lệ; cấm tự thêm luật mới ở cao trào để cứu nhân vật. |
| **RULE-002** | Quy tắc đã nêu phải có chức năng | Mọi quy tắc đều phải được kích hoạt, gây hậu quả hoặc dùng ở cao trào; xóa quy tắc trang trí. |
| **TWIST-001** | Twist bất ngờ nhưng hợp lý khi nghe lại | Twist phải diễn giải lại dữ kiện đã có, không nhét thông tin mới toanh ở phút cuối. |
| **TWIST-002** | Gieo manh mối trước lời giải | Chỉ rõ vị trí gieo ở phần 1–3 và vị trí thu hoạch ở phần 4–5. |
| **RET-002** | Mỗi beat phải đổi trạng thái câu chuyện | Đổi kiến thức, nguy cơ, mục tiêu hoặc lựa chọn; cắt các đoạn hỏi–đáp lặp thông tin. |
| **CHAR-002** | Nhân vật chủ động, lựa chọn có cái giá | Nhân vật tự hành động theo thông tin mình có, không đứng yên chờ người khác giải thích hộ. |
| **END-001** | Kết thúc trả lời đúng lời hứa mở đầu | Tập lẻ phải trọn vẹn độc lập, không ép xem tập sau mới hiểu. |
| **AUD-002** | Nhịp câu đa dạng cho văn nói | Xen câu ngắn (5–10 chữ) ở đoạn căng thẳng với câu vừa (15–22 chữ) ở đoạn dẫn. |
| **QA-001** | Kiểm tra continuity trước khi sinh audio | Đối chiếu bảng timeline, vị trí đồ vật, kiến thức nhân vật sau mỗi lần sửa lớn. |

---

## 4. Ban List — Các cụm từ "mùi dịch AI / văn mẫu" CẤM DÙNG
Tuyệt đối không dùng các cụm sau (hãy thay bằng chi tiết cụ thể đời thực):
- ❌ *"Trong một đêm mưa tầm tã..."*, *"Bóng tối bao trùm lấy..."*, *"Một cảm giác lạnh lẽo bao trùm"*
- ❌ *"Không khỏi rùng mình"*, *"Bất giác"*, *"Đôi mắt ánh lên tia..."*, *"Hít sâu một hơi"*
- ❌ *"Trái tim như muốn nhảy khỏi lồng ngực"*, *"Không khí bỗng trở nên ngột ngạt đến đáng sợ"*
- ❌ *"Sâu thẳm trong tâm trí"*, *"Như có một bàn tay vô hình"*, *"Khóe môi khẽ nhếch lên"*
- ❌ *"Thế nhưng, mọi chuyện không đơn giản như vậy"*, *"Tôi chợt nhận ra một sự thật kinh hoàng"*
- ❌ Câu dài quá 25–30 từ dính nhiều mệnh đề *"mà... tuy nhiên... hơn nữa..."* gây hụt hơi khi đọc.

---

## 5. Đoạn văn mẫu (Few-Shot Voice Rhythm — Chỉ học nhịp kể, không chép nội dung)

> Hai giờ mười lăm phút sáng, cái quạt treo tường trong chốt bảo vệ bỗng kêu "cạch" một tiếng rồi dừng hẳn. Cả tầng hầm B2 rơi vào im phăng phắc. Chỉ còn tiếng bóng đèn tuýp trên đầu tôi rè rè, chớp nhẹ hai cái.
>
> Tôi cúi xuống nhìn màn hình camera ô số 4. Trống trơn. Vẫn mấy hàng xe máy dựng ngay ngắn, phủ lớp bụi mỏng. Vậy mà rõ ràng vừa nãy tôi nghe tiếng gót giày gõ xuống nền xi măng. Cộc. Cộc. Chậm lắm. Đi thẳng về phía cửa kính chốt trực.
>
> Tôi với tay kiểm tra lại tờ giấy dán cạnh máy in vé. Dòng thứ hai bị gạch dưới bằng bút bi đỏ, nét run run: *"Nếu sau hai giờ có người đứng ngoài gọi tên anh, tuyệt đối không nhìn lên gương chiếu hậu đặt góc trái."*
>
> Lúc đó tôi mới để ý. Cái gương cầu lồi ngoài cột trụ... đang xoay thẳng vào trong phòng.

---

## 6. Quy ước Thẻ Đạo Diễn cho Tự Động Hóa Colab (Director Cue Tags)
Khi chạy **Prompt 5 (Audio Pass)** trên ChatGPT, yêu cầu chèn đúng các thẻ sau trên **dòng riêng** để Colab tự động tách cảnh, chèn SFX, ngắt nhạc và ghép video 100% không cần kéo tay:

| Thẻ chuẩn | Tác dụng trên Colab | Ví dụ |
|---|---|---|
| `[SCENE: 01 \| Mô tả cảnh POV tiếng Anh]` | Đánh dấu mốc đổi ảnh minh họa (3–5 cảnh/tập) + tự tạo prompt ảnh SDXL-Lightning | `[SCENE: 01 \| First-person POV dim underground parking booth in Vietnam at 2am, flickering fluorescent tube, wet concrete floor, moody dark cinematic, no people]` |
| `[NGHỈ 1.5s]` | Chèn khoảng lặng chính xác (từ `0.5s` đến `4.0s`) | `[NGHỈ 1.5s]` |
| `[NHẠC TẮT 1.5s]` | Tự động hạ nhạc nền về im lặng hoàn toàn trước cú ngoặt rồi bật lại | `[NHẠC TẮT 1.5s]` |
| `[SFX: ten_file]` | Chèn hiệu ứng âm thanh từ `/assets/sfx/ten_file.wav` ở `-16dB` | `[SFX: go_cua]`, `[SFX: buoc_chan]`, `[SFX: nhip_tim]`, `[SFX: boom_impact]`, `[SFX: static_glitch]` |
| `[VOICE: narrator]` / `[VOICE: radio]` / `[VOICE: alt]` | Đổi giọng hoặc tự áp hiệu ứng điện thoại/băng ghi âm (`radio`) bằng FFmpeg | `[VOICE: radio]` *(đoạn băng ghi âm)* → `[VOICE: narrator]` |

---

## 7. Chuẩn kỹ thuật hình ảnh & âm thanh (Specs)
- **Âm thanh (4 Track):** Voice `-14 LUFS` (HPF 80Hz + Compressor) · Dark Ambient `-24dB` · Ambience nền (mưa/đèn rè) `-30dB` · SFX `-16dB`.
- **Hình ảnh Kinh dị:** 3–5 ảnh POV 16:9 (`1280x720` hoặc `1920x1080`), **không vẽ cận mặt nhân vật lặp lại**, slow zoom `100% → 108%`, overlay mưa nhẹ / film grain / khung CCTV, chuyển cảnh fade đen `1.2s`.
- **Thumbnail:** 1 chủ thể rõ ràng + tối đa 3–4 chữ to dễ đọc khi thu nhỏ còn `320px` chiều rộng.
