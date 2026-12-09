# AI Content Studio — Bản thiết kế vận hành thực chiến (v2.1)

**Phiên bản:** 2.1 (Nâng cấp từ [v1.0](file:///C:/AI-CONTENT/AI_Content_Studio_Knowledge_Base_v1.md)) · **Ngày:** 08/12/2026  
**Mục tiêu:** Xây dựng quy trình 1 người sản xuất truyện audio/minh họa nguyên bản bằng AI + biên tập thủ công, ưu tiên ra sản phẩm chất lượng thật, tích lũy tri thức dùng được ngay và tối ưu khả năng sống sót dài hạn.  
**Điều kiện thực tế:** 1 người làm solo, không lộ mặt, ngân sách thử nghiệm 0–500.000 VNĐ, ưu tiên khán giả Việt Nam trước (có thể mở rộng ngoại ngữ sau khi chứng minh mô hình).

> Tài liệu v2 kế thừa nền tảng tư duy tỉnh táo và kỷ luật bản quyền/chính sách của v1, nhưng **cắt bỏ phần hành chính rườm rà không hợp làm solo**, chuyển trọng tâm sang những yếu tố quyết định lượt xem và thời gian xem ngoài thực tế: **Packaging (kéo click) → Voice & Sound Design (giữ chân) → Pacing & Tính nguyên bản (xây fan & bật kiếm tiền)**.

---

## Tóm tắt nâng cấp từ v1.0 sang v2.0

| Khía cạnh | Thiết kế v1.0 | Nâng cấp thực chiến v2.0 | Lý do thực tế |
|---|---|---|---|
| **Kho tri thức MVP** | 9 thực thể CSV + vòng đời 7 trạng thái + chống trùng 6 bước | **4 file cốt lõi** (`research`, `playbook`, `brand_kit_rights`, `tracker`); chỉ mở rộng khi ≥15 tập | Giảm ma sát nhập liệu cho 1 người; tránh bỏ cuộc vì "hành chính hóa" |
| **Nội dung tri thức** | Thẻ nguyên tắc tổng quát (dễ trùng kiến thức LLM đã biết) | Tập trung vào thứ AI thiếu: **Packaging, Beat Sheet theo phút, Văn nói mẫu, Ban List từ cấm AI** | Tạo khác biệt rõ rệt khi sinh kịch bản |
| **Nghiên cứu nguồn** | Chọn 4 tốt + 4 bình thường, chỉ quan sát nội dung | **Lọc Outlier** (kênh nhỏ, view đột biến) + soi **Most Replayed** + **đào Top 50 Comments** | Tận dụng dữ liệu phản hồi công khai miễn phí có giá trị cao nhất |
| **Thứ tự sáng tác** | Brief → Kịch bản → Dựng xong mới làm Tiêu đề/Thumbnail | **Packaging First:** Chốt 1/10 cặp Tiêu đề + Thumbnail + Premise trước khi viết | Kênh 0 sub không có Packaging mạnh sẽ không có người bấm để nghe kịch bản |
| **Giọng đọc & Âm thanh** | Ước tính 20–45p, TTS ≤200k/tháng; gộp sound vào bước dựng | **Ưu tiên #1:** Tự thu giọng thật (lọc ồn AI / đổi nhẹ pitch hoặc mua mic 250–350k dùng lâu dài) + **Sound Design tách riêng** | Âm thanh quyết định 70–80% retention truyện audio; tránh rủi ro YPP "giọng AI công nghiệp" |
| **Hình ảnh & Thời lượng** | 6–12 phút (6–12 ảnh) + cắt 1–2 clip dọc đăng 3 nền tảng ngay | **Tháng 1 chỉ tập trung YouTube dài 10–15 phút** (3–5 ảnh POV nhất quán, tránh vẽ cận mặt) + **ghép Compilation 45–60 phút** | Vượt mốc 8p bật Mid-roll sau này; tránh lỗi ảnh AI lệch mặt & video dọc đơ hình |
| **Đo lường & Thử nghiệm** | Thiết kế `EXP-001` đối chứng ngay từ đầu, log 24h/7d/28d ở 3 nơi | Tập 1–5 **chỉ đo năng lực vận hành**; chỉ đọc CTR/Retention khi ≥1.000 impressions/tập | Tránh ngộ nhận từ nhiễu dữ liệu nhỏ ở kênh mới |
| **Bộ Prompt** | Gộp yêu cầu sáng tạo chung với nhiều ràng buộc kiểm duyệt | **Tách 5 prompt chuyên biệt** (Outlier → Packaging → Beat Sheet → Few-Shot Draft → Audio Pass) | Giữ chất lượng kể chuyện tự nhiên, không bị khô như văn báo cáo |

---

## Bổ sung v2.1 — Học từ lần phản biện Pilot #1 (08/12/2026)

- Thêm một cổng **Story Critic & Logic Validator** bắt buộc trước Audio Pass và sản xuất tài sản.
- Thêm 10 nguyên tắc tái sử dụng, một mẫu kiểm tra logic và một prompt phản biện độc lập.
- Bằng chứng hiện tại là nhận định biên tập từ [pilot “2:17 Sáng, Máy Giữ Xe In Ra Tấm Vé Mang Tên Tôi”](https://chatgpt.com/library?file_id=libfile_0c1fb0ff4aa081918a26a5b1ce37085e&account_id=personal), chưa có số liệu khán giả. Không được đánh đồng điểm chấm nội bộ với CTR, retention hay doanh thu.
- Giữ mô hình 4 file cốt lõi của v2.0. Các thẻ dưới đây là phần bổ sung để đưa vào `02_playbook.md` khi triển khai bộ file studio; tài liệu này chưa xác minh quyền truy cập hoặc sửa các file cục bộ được liên kết trong v2.0.

---

## 1. Chiến lược & Phạm vi MVP thực chiến

### 1.1. Ba trụ cột sống còn của kênh kể chuyện không lộ mặt

Trong thực tế vận hành kênh truyện audio trên YouTube Việt Nam, thứ tự ưu tiên sức lực nên phân bổ như sau:

1. **Packaging (35% quyết định thành bại ở kênh mới):** Ý tưởng lõi (Premise) + Tiêu đề + Thumbnail. Phải trả lời trong 2 giây: *"Tại sao một người lạ lúc 11 giờ đêm phải bấm vào video của kênh 0 sub này?"*
2. **Voice & Sound Design (40% quyết định giữ chân):** Giọng kể tự nhiên, có nhịp thở và sắc thái + nhạc nền ambient + tiếng động môi trường đúng nhịp. Người nghe truyện thường nghe nền (tắt màn hình hoặc ít nhìn); âm thanh kém sẽ mất khán giả ngay trong 15 giây đầu.
3. **Kịch bản văn nói & Nhịp truyện (25% quyết định quay lại):** Câu ngắn, dễ nghe bằng tai, không sến kiểu dịch thuật AI, mỗi 2–3 phút có một bước ngoặt hoặc câu hỏi mới giữ tò mò, kết có dư âm.

### 1.2. Chọn 1 nền tảng & 1 ngách chủ lực cho 30 ngày đầu

- **Nền tảng duy nhất Tháng 1:** **YouTube video dài (10–15 phút/tập)**.
  - Lý do: Vượt ngưỡng **8 phút** (điều kiện có quảng cáo giữa video khi bật YPP sau này), phù hợp thói quen nghe truyện buổi tối của khán giả Việt, và dễ tích lũy **4.000 giờ xem** thông qua Playlist và video tổng hợp (Compilation).
  - *Shorts / TikTok / Facebook Reels:* Tạm gác sang Tháng 2 (khi quy trình tập dài đã ổn định dưới 5 giờ/tập), và khi làm sẽ viết thành **mini-story 45–60 giây độc lập** (đổi khung hình mỗi 2–4 giây), không cắt thô từ video dài ảnh tĩnh.
- **Ba hướng ngách hư cấu khả thi nhất cho 1 người, 0–500k VNĐ, khán giả Việt Nam:**
  1. **Quy tắc quái đàm bối cảnh Việt Nam (Vietnamese Rules Horror):** Trực đêm chung cư cũ, bảo vệ bãi xe hầm, nhà nghỉ ven đèo, ca trực trạm gác... *Lợi thế:* Cấu trúc chặt (đưa quy tắc → tình huống phá vỡ → giải mã logic), kích thích khán giả bình luận đoán luật rất mạnh.
  2. **Hồ sơ / Sổ trực ca / Băng ghi âm hư cấu (Audio Log / Found Footage):** Trình bày dạng tệp hồ sơ, bản vẽ cũ hoặc khung hình camera an ninh (CCTV) tĩnh có đồng hồ chạy giây. *Lợi thế:* Siêu tiết kiệm công làm hình ảnh, không bao giờ lỗi mặt nhân vật, nhận diện kênh cực riêng.
  3. **Sinh tồn / Giả thuyết rợn người gần thực tế (Near-future Thriller):** Mất điện 72 giờ, tin nhắn từ số đã khóa, khu cách ly bất thường... *Lợi thế:* Sau này rất dễ dịch/làm kênh phụ tiếng Anh vì ít rào cản văn hóa địa phương.

> **Nguyên tắc bắt buộc (kế thừa v1):** Không tự nhận truyện hư cấu là chuyện có thật; gắn nhãn hư cấu rõ ràng; mọi tác phẩm phải do người vận hành sáng tác/biên tập thực chất và không sao chép nhân vật, lời thoại hay chuỗi tình tiết đặc trưng của tác phẩm khác.

---

## 2. Mô hình vận hành Packaging-First

```mermaid
flowchart TD
    A["1. Soi Outlier & Top Comments"] --> B["2. Playbook sống<br/>(Patterns + Ban List + Specs)"]
    B --> C["3. Packaging First<br/>(Chọn 1/10 cặp Title + Thumb)"]
    C --> D["4. Beat Sheet 10-15p<br/>& Kịch bản Few-Shot"]
    D --> Q{"5a. Story Critic & Logic Validator<br/>Duyệt và sửa kịch bản"}
    Q -->|Chưa đạt| D
    Q -->|Đạt| E{"5b. Audio Pass (Đọc to)<br/>& Kiểm tra nguyên bản"}
    E -->|Vấp / Sến / Giống nguồn| D
    E -->|Đạt| F["6. Giọng đọc<br/>(Tự thu hoặc TTS tốt)"]
    F --> G["7. 3-5 ảnh POV<br/>+ Sound Design + Template dựng"]
    G --> H{"8. QA nhanh 10 phút"}
    H -->|Lỗi âm/hình/quyền| G
    H -->|Đạt| I["9. Xuất bản YouTube"]
    I --> J["10. Tracking thực dụng<br/>(Tập 1-5: đo sức | Tập 6+: đo chỉ số)"]
    J --> B
```

### Quy tắc phân vai rõ ràng

- **Người vận hành:** Chọn ngách, chọn Outlier, chọn Packaging, đọc to biên tập văn nói, quyết định giọng đọc/sound, duyệt nguyên bản và ghi 1 bài học/tập.
- **AI (LLM):** Tổng hợp comment đối thủ, gợi ý nhiều phương án Packaging, dựng khung Beat Sheet, viết bản nháp theo đúng văn mẫu (Few-Shot) và Ban List, gợi ý cue âm thanh/hình ảnh.
- **Tuyệt đối tránh:** Đưa toàn bộ kịch bản gốc của người khác vào prompt để "viết lại cho khác đi"; để AI tự duyệt hoặc tự đẩy video hàng loạt chưa qua kiểm tra giọng/nhịp.

---

## 3. Kho tri thức 2 tầng (Lean MVP → Scale)

### 3.1. Tầng 1 — Lean Studio cho 30–60 ngày đầu (4 file cốt lõi)

Cấu trúc đã được khởi tạo sẵn trong [studio/](file:///C:/AI-CONTENT/studio):

```text
c:\AI-CONTENT\
├── AI_Content_Studio_Knowledge_Base_v1.md   # Bản gốc tham chiếu
├── AI_Content_Studio_Knowledge_Base_v2.md   # Bản thiết kế thực chiến (file này)
└── studio/
    ├── 01_research_outliers.md              # Soi video đột biến + Most Replayed + Comments
    ├── 02_playbook.md                       # Kho tri thức sống: Patterns, Beat Sheet, Ban List, Specs
    ├── 03_brand_kit_rights.md               # Hồ sơ quyền tài sản dùng chung cả mùa (duyệt 1 lần)
    ├── 04_tracker.csv                       # 1 bảng theo dõi tất cả tập (thời gian, chi phí, chỉ số)
    └── episodes/
        └── EP001/
            └── brief_and_script.md          # Bản làm việc trọn gói cho Tập 1 (từ Packaging đến QA)
```

**Vì sao 4 file này hoạt động tốt hơn 9 bảng CSV ở giai đoạn đầu?**
1. **`02_playbook.md`** luôn đủ ngắn (2–4 trang) để copy thẳng phần liên quan vào prompt mỗi khi viết tập mới — không cần tìm kiếm phức tạp hay lo trùng thẻ.
2. **`03_brand_kit_rights.md`** kiểm tra bản quyền **1 lần duy nhất** cho bộ font, kho nhạc nền, kho SFX, công cụ ảnh và giọng đọc của cả kênh. Mỗi tập chỉ cần ghi ngoại lệ nếu dùng thêm tài sản ngoài danh sách chuẩn.
3. **`04_tracker.csv`** lưu 1 dòng/tập; giữ quy tắc dữ liệu sạch của v1: chỉ số không có thì ghi `NA` (không điền `0`), ngày dùng ISO `YYYY-MM-DD`.

### 3.2. Tầng 2 — Điều kiện nâng cấp (chỉ làm khi vượt ngưỡng)

Chỉ nâng cấp sang kho thẻ tách rời, Python CLI validate/FFmpeg hoặc SQLite/Web UI khi **đồng thời đạt cả 3 điều kiện**:
- Đã xuất bản tối thiểu **15 tập nguyên bản** đúng lịch mà không bị kiệt sức.
- Kênh có tín hiệu nhu cầu thật (ví dụ: có ít nhất 2–3 tập đạt >5.000 lượt xem tự nhiên hoặc bình luận đòi tập mới đều đặn).
- File `02_playbook.md` đã vượt quá ~15 trang khiến việc tra cứu thủ công bắt đầu chậm.

Khi nâng cấp, chỉ cần **4 trạng thái tri thức thực dụng** (rút từ 7 trạng thái ở v1):
- `draft` (mới quan sát/giả thuyết) → `tested` (đã thử 1–2 tập) → `proven` (nhất quán qua ≥3 tập đủ impressions) → `retired` (không hiệu quả hoặc phản tác dụng, giữ lại để không lặp lỗi).

---

## 4. Quy trình nghiên cứu thực chiến (Outlier + Comment Mining)

Không cần phân tích 20–50 video. Trong 2 ngày đầu, chỉ cần phân tích **5–8 video mục tiêu** theo quy trình 15 phút/video:

### 4.1. Cách chọn mẫu thông minh (Outlier First)

1. **Ưu tiên 70% nguồn tiếng Việt** (đúng gu khán giả mục tiêu) + **30% nguồn Trung/Anh** (Douyin, Bilibili, YouTube EN với từ khóa như `规则怪谈`, `悬疑故事`, `rules horror`, `nosleep audio`) để học cấu trúc và twist mới.
2. **Tìm Outlier:** Ưu tiên video có tỷ lệ **Views / Số Sub của kênh ≥ 3 lần** (ví dụ kênh 8.000 sub nhưng video đạt 80.000 view) đăng trong 12 tháng gần nhất. Kênh nhỏ vẫn lên view chứng tỏ **Packaging + Premise tự thân đủ mạnh**, ít bị nhiễu bởi danh tiếng sẵn có của chủ kênh.
3. Chọn thêm **2 video có view thấp** của *cùng chính các kênh đó* để so sánh trực tiếp: khác biệt nằm ở tiêu đề, bối cảnh, độ dài hay 30 giây đầu?

### 4.2. Ba mỏ dữ liệu công khai phải khai thác (thay vì đoán mò)

1. **Packaging:** Chụp/ghi lại cấu trúc Tiêu đề + bố cục Thumbnail + 1 câu lời hứa nội dung.
2. **Thanh `Most Replayed` trên YouTube:** Rê chuột trên timeline để xem đỉnh sóng cao nhất nằm ở phút/giây nào → tua đến đó xem họ vừa dùng kỹ thuật gì (cú ngoặt, câu thoại ám ảnh, âm thanh bất ngờ).
3. **Đào Top 30–50 bình luận (Comment Mining):** Phân loại nhanh bình luận khán giả vào 3 nhóm:
   - *Đoạn khiến họ thích/nổi da gà* (cơ chế tạo cảm xúc thật sự hoạt động).
   - *Điểm khiến họ khó chịu* ("nhạc nền to quá", "giọng AI đọc sai tên", "kết hụt hẫng", "dẫn nhập dài dòng") → **đây là cơ hội để bạn làm tốt hơn đối thủ ngay từ tập 1**.
   - *Câu hỏi hoặc suy đoán của người xem* → gợi ý chủ đề cho tập mới.

> **Tuân thủ bản quyền:** Chỉ lưu link, metadata công khai và ghi chú phân tích do bạn tự viết vào [01_research_outliers.md](file:///C:/AI-CONTENT/studio/01_research_outliers.md). Không tải lậu video, không chép toàn bộ kịch bản có bản quyền.

---

## 5. Quy trình sáng tác Packaging-First & Biên tập văn nói

### 5.1. Bước 1: Chốt Packaging trước khi viết 1 dòng kịch bản

Trước mỗi tập, tạo **5–10 phương án** gồm `[Tiêu đề] + [Hình dung Thumbnail 3 chi tiết] + [Câu mở đầu 15 giây]` rồi tự lọc bằng 3 câu hỏi:
1. Người lạ lướt điện thoại lúc 11 giờ đêm có hiểu ngay xung đột trong **2 giây** không?
2. Bối cảnh có đủ **đời thường, gần gũi** để tạo cảm giác rợn thật không (thay vì tên tiểu thuyết trừu tượng)?
3. Ảnh Thumbnail có thể truyền tải cảm giác chỉ với **1 chủ thể chính + tối đa 3–4 chữ ngắn** (hoặc không chữ) không?

**Ví dụ nâng cấp trực tiếp cho Project P001 từ v1.0:**

| Phiên bản | Tiêu đề | Đánh giá thực tế (kênh 0 sub) |
|---|---|---|
| **v1.0 (Gốc)** | *Thành Phố Sau 0 Giờ — Tập 1: Cánh cửa không có trên bản đồ* | Hay về mặt thế giới quan, nhưng nghe giống tiểu thuyết dịch, thiếu điểm neo đời thực nên khó kéo CTR từ người lạ. |
| **v2.0 (Nâng cấp A — Bối cảnh nghề nghiệp)** | *Ca trực đêm dưới hầm thoát nước cũ, tôi mở cánh cửa không có trên bản vẽ...* | Cụ thể, đời thực, hình dung ra ngay khung cảnh & cảm giác tò mò trong 2 giây. |
| **v2.0 (Nâng cấp B — Nhấn quy luật đánh đổi)** | *Đừng đi vào con hẻm chỉ mở sau 0 giờ — mỗi bước qua, bạn sẽ quên tên một người thân* | Nhấn thẳng lời hứa kịch tính & cảm xúc mất mát, rất hợp tệp nghe truyện đêm VN. |

*(Thế giới quan "Thành Phố Sau 0 Giờ" vẫn được giữ nguyên làm Story Bible cho cả mùa 5 tập, nhưng tên từng tập trên YouTube phải được đóng gói như một câu chuyện độc lập cuốn hút ngay cả khi người xem chưa biết đến series!)*

### 5.2. Bước 2: Khung nhịp Beat Sheet cho tập 10–12 phút (~1.700–2.100 từ)

| Mốc thời gian | Độ dài ước tính | Nhiệm vụ bắt buộc | Sai lầm AI hay mắc |
|---|---|---|---|
| **0:00 – 0:30** | ~80–100 từ | **Hook xác nhận lời hứa tiêu đề:** Vào thẳng cảnh bất thường / lời cảnh báo / hậu quả (In Medias Res). Không chào hỏi dài dòng. | Mở bài kiểu *"Trong một đêm mưa tầm tã ở thành phố..."* khiến khán giả thoát ngay. |
| **0:30 – 2:30** | ~300–350 từ | **Neo đời thực & Dấu hiệu #1:** Giới thiệu công việc/bối cảnh quen thuộc bằng 2–3 chi tiết cụ thể (mùi, âm thanh, giờ giấc) rồi thả dấu hiệu lệch chuẩn đầu tiên. | Mô tả tiểu sử nhân vật dài dòng không liên quan xung đột. |
| **2:30 – 6:00** | ~550–650 từ | **Lộ quy luật & Thử nghiệm thất bại:** Nhân vật thử cách giải thích hợp lý ngoài đời nhưng bất thành → nhận ra quy luật/cái giá phải trả. | Cho nhân vật hành động phi logic chỉ để câu giờ. |
| **6:00 – 9:30** | ~550–650 từ | **Leo thang & Lựa chọn trả giá:** Đặt nhân vật vào tình thế bắt buộc phải hy sinh thứ quan trọng (ví dụ: đánh đổi ký ức quý giá) → tung cú ngoặt hợp logic đã cài manh mối từ đầu. | Cú ngoặt "trên trời rơi xuống" không có manh mối trước đó. |
| **9:30 – 11:30** | ~250–350 từ | **Cao trào giải quyết & Dư âm mở:** Giải quyết trọn vẹn xung đột chính của tập, để lại 1 chi tiết ám ảnh hoặc manh mối nhẹ kết nối tập sau. | Giải thích triết lý dài dòng ở đoạn kết làm tụt cảm xúc. |

### 5.3. Bước 3: Biên tập văn nói & Audio Pass (Bắt buộc)

1. **Dùng Few-Shot + Ban List:** Khi nhờ AI viết từng phân đoạn (mỗi lần 400–600 từ, không bắt AI viết 1 phát hết 2.000 từ vì AI sẽ tự cắt bớt chi tiết ở nửa sau), luôn dán kèm đoạn văn mẫu giọng kể và danh sách từ cấm trong [02_playbook.md](file:///C:/AI-CONTENT/studio/02_playbook.md).
2. **Audio Pass (Test đọc to thành tiếng):** Đọc thành tiếng toàn bộ kịch bản trước khi thu/tạo giọng:
   - Câu nào quá 25–30 chữ khiến đọc bị hụt hơi → tách làm 2 câu ngắn.
   - Từ nào nghe cứng kiểu sách dịch (VD: *"một cảm giác lạnh lẽo bao trùm"*, *"không khỏi rùng mình"*, *"bất giác"*) → đổi sang cách nói đời thường (*"sống lưng tôi lạnh toát"*, *"tay tôi khựng lại"*).
   - Đánh dấu trực tiếp các điểm ngắt nghỉ `[NGHỈ 1.5s]` và tiếng động `[SFX: tiếng cửa sắt kẽo kẹt]` ngay trên kịch bản.

---

### 5.4. Story Critic & Logic Validator — Cổng duyệt kịch bản trước sản xuất (bổ sung v2.1)

Không đưa bản nháp đầu tiên vào TTS, tạo ảnh hoặc dựng video. Tách vai trò biên kịch và phản biện; AI có thể thực hiện ở lượt riêng nhưng người vận hành phải duyệt cuối.

**Luồng thực hiện:**

1. Đọc bản đầy đủ với tư cách người nghe lần đầu. Ghi nơi muốn nghe tiếp, nơi có thể mất hứng, câu hỏi còn mở. Không xem lời giải của tác giả trước lượt này.
2. Lập hồ sơ logic: timeline, vị trí/di chuyển nhân vật và đồ vật, nhân vật biết gì ở mỗi thời điểm, quy tắc thế giới, lời hứa của title/hook. Đánh dấu mọi chi tiết thiếu căn cứ hoặc mâu thuẫn.
3. Kiểm tra những yếu tố tạo hồi hộp: mục tiêu, nguy cơ, thời hạn (nếu phù hợp), lựa chọn, cái giá. Mỗi beat cần thay đổi một trạng thái có ý nghĩa, không chỉ tăng số lượng sự kiện.
4. Kiểm tra manh mối và payoff: xác định từng bí ẩn chính, manh mối gieo ở đâu, kết giải đáp ở đâu, có mâu thuẫn không. Twist phải hợp lý khi nghe lại; không thêm quy luật mới vô cớ ở cao trào.
5. Phân loại vấn đề: **Critical** (mâu thuẫn cốt lõi, quyền/safety, kết không giải quyết lời hứa); **Major** (nhịp, động cơ, cao trào yếu); **Minor** (câu chữ, độ mượt). Sửa Critical/Major trước, giữ Hook và chi tiết đã tốt.
6. Viết lại đoạn bị ảnh hưởng và rà soát toàn văn để tránh sinh lỗi mới. Chạy Audio Pass trên bản đã sửa; đọc thử/TTS để đo thời lượng thật, không suy đoán từ số chữ.
7. Lưu kết quả ngắn trong brief_and_script.md: lỗi, phiên bản sửa, quyết định cuối. Chuyển sang sản xuất khi không còn Critical/Major chưa xử lý. Lỗi nhỏ có thể chấp nhận nếu ghi lý do.

**Bảng kiểm chất lượng (thang 0–10 do người biên tập đánh giá; không phải số liệu thực nghiệm):**

| Tiêu chí | Câu hỏi duyệt |
|---|---|
| Packaging & Hook | Hiểu ngay lời hứa? 30 giây đầu có biến cố và đúng title? |
| Độ lôi cuốn & pacing | Có khoảng trũng dài vì giải thích, hỏi–đáp hay diễn biến lặp? |
| Logic & continuity | Thời gian, không gian, đồ vật và kiến thức nhân vật nhất quán? |
| Quy luật | Điều kiện, hậu quả, ngoại lệ và cách hóa giải rõ tới mức cần thiết? |
| Nhân vật | Có mục tiêu và chủ động quyết định? Hành động có hợp kiến thức/động cơ? |
| Cao trào & twist | Cái giá có ý nghĩa? Lời giải bất ngờ nhưng có bằng chứng từ trước? |
| Kết thúc | Giải quyết xung đột chính, không bắt buộc phần sau mới hiểu? |
| Văn nói & audio | Dễ nghe, đa dạng nhịp câu, không sáo rỗng, thời lượng đo thực tế? |
| Tính nguyên bản & quyền | Không sao chép biểu đạt đặc trưng; tài sản hợp lệ; gắn nhãn phù hợp? |

Không lấy điểm trung bình cao để bỏ qua một lỗi Critical. Có thể dùng 8/10 như mục tiêu biên tập nội bộ, không phải ngưỡng đảm bảo video thành công.

**Mẫu ghi nhận tối giản (dùng trong hồ sơ từng tập):**

| ID | Vị trí/đoạn | Bằng chứng trong bản nháp | Vấn đề và mức độ | Sửa thế nào | Trạng thái |
|---|---|---|---|---|---|
| QA-01 | Mốc giờ quá khứ | Chi tiết A mâu thuẫn chi tiết B | Critical | Chọn một timeline, chỉnh mọi đoạn liên quan | Open |

**Case study — Pilot #1 (trước khi sửa):**

- Giữ câu mở đầu tấm vé mang tên người kể và giọng người thân đã mất; bối cảnh hầm giữ xe phù hợp audio + ảnh POV.
- Làm rõ vai trò của 02:17, lý do vé mang tên Khải, cách thực thể bắt chước và điều kiện chấm dứt hiện tượng. Không cần giải thích mọi yếu tố siêu nhiên, nhưng phải giải quyết những câu hỏi do chính premise hứa hẹn.
- Đối chiếu mốc 02:11, 02:16, lời kể “mười phút sau” và 02:17; chọn trình tự nhất quán. Xử lý chi tiết túi giao hàng được tìm/nhắc lại và đường đi của vé từ túi chú Hùng tới ngăn kéo.
- Ba quy tắc phải có vai trò, hậu quả hoặc lý do tồn tại. Ví dụ quy tắc nhận diện giọng giả phải có manh mối gieo trước; không tự thêm cơ chế mới để cứu cao trào.
- Rút ngắn đoạn hỏi chuyện và thú nhận kéo dài, biến phát hiện thành thay đổi nguy cơ, lựa chọn và kế hoạch của nhân vật.
- Cân nhắc twist nối hồ sơ “đã ra” sai với các tấm vé và cảm giác tội lỗi. Đây là **phương án chỉnh sửa**, chưa phải nội dung đã sửa hay hiệu quả đã đo.
- Không mô tả nhân vật tự xử lý tình huống ngập/điện nguy hiểm như hướng dẫn thực tế; để lực lượng có chuyên môn xử lý nguy hiểm vật lý, nhân vật xử lý bí ẩn và quyết định đạo đức.
- Truyện có kết, nhưng payoff thiếu sức nặng. Đa dạng câu dài/ngắn, bỏ hỏi–đáp không tạo tiến triển. Đo lại thời lượng với TTS sau khi sửa.

### 5.5. Thẻ tri thức bổ sung vào Playbook (v2.1)

Nguồn chung: phản biện nội bộ Pilot #1 ngày 08/12/2026. Trạng thái tất cả: **draft / nhận định biên tập, chưa kiểm chứng với khán giả**. ID dùng để tái sử dụng và tránh trùng; nếu playbook thực tế đã có cùng nguyên tắc, hợp nhất evidence, không tạo bản ghi trùng.

| Knowledge ID | Nguyên tắc | Cách áp dụng / điều kiện kiểm tra |
|---|---|---|
| STORY-002 | Mỗi bí ẩn quan trọng cần payoff | Lập bảng câu hỏi–manh mối–lời giải; bí ẩn phụ có thể để ngỏ nếu không phá lời hứa chính. |
| RULE-001 | Quy luật siêu nhiên nhất quán và có hệ quả | Ghi điều kiện kích hoạt, tác động, phạm vi và ngoại lệ. Không đổi luật để cứu nhân vật. |
| RULE-002 | Quy tắc đã nêu phải có chức năng | Mỗi quy tắc phải được minh họa, có hậu quả, giải thích hoặc được dùng ở cao trào; bỏ quy tắc trang trí. |
| TWIST-001 | Twist bất ngờ nhưng hợp lý khi nhìn lại | Kiểm tra cách twist diễn giải lại dữ kiện cũ, không chỉ đưa thêm thông tin mới vào cuối. |
| TWIST-002 | Gieo manh mối trước lời giải | Chỉ vị trí gieo và thu hoạch; manh mối đủ công bằng nhưng không tiết lộ quá sớm. |
| RET-002 | Mỗi beat thay đổi trạng thái câu chuyện | Đánh dấu thay đổi kiến thức, mục tiêu, nguy cơ, quan hệ hay lựa chọn; cắt đoạn lặp không có chức năng. |
| CHAR-002 | Nhân vật chủ động và lựa chọn có hệ quả | Kiểm tra động cơ và thông tin họ có khi quyết định; không để nhân vật chỉ nhận lời giải. |
| END-001 | Kết thúc trả lời lời hứa mở đầu | Giải quyết xung đột chính, cho thấy hậu quả; dư âm khác với bỏ dở câu chuyện. |
| AUD-002 | Nhịp câu đa dạng để nghe tự nhiên | Xen câu ngắn ở điểm căng thẳng với câu dài vừa phải; đọc thử thay vì chấm bằng mắt. |
| QA-001 | Kiểm tra continuity trước render | Dùng timeline, bảng đồ vật, trạng thái nhân vật, luật và payoff; rà lại toàn văn sau mỗi sửa lớn. |

**Cách học tiếp:** Sau khi xuất bản, liên kết ID đã áp dụng với tập, phiên bản kịch bản và chỉ số nếu có. Không suy ra tác động riêng của một thẻ từ một video duy nhất. Khi có kết quả trái chiều, ghi phản chứng và phạm vi áp dụng; không xóa nhận định cũ. Mỗi tuần chỉ ưu tiên 1–2 nguyên tắc để thử nghiệm, tránh làm mọi kịch bản theo một khuôn.

---

## 6. Sản xuất thực tế: Giọng đọc – Hình ảnh – Âm thanh – Template

### 6.1. Giọng đọc (Điểm quyết định thành bại #1)

So sánh thực tế trong ngân sách 0–500.000 VNĐ:

| Phương án | Chi phí | Cảm xúc & giữ chân | An toàn YPP | Khuyến nghị |
|---|---:|---|---|---|
| **A. Tự thu bằng điện thoại + xử lý lọc ồn AI** *(Adobe Podcast Enhance free / Audacity)* | **0đ** (hoặc mua mic cài áo/condenser 250–350k **1 lần dùng cả năm**) | **Cao nhất** (có nhịp thở, sợ hãi, ngập ngừng thật) | **Rất cao** | **Ưu tiên số 1.** Đọc chậm hơn bình thường 10–15%, ngồi gần tủ quần áo/rèm vải để triệt tiếng vang. |
| **B. Tự thu + chỉnh nhẹ pitch (-1 đến -2 semitone) hoặc Speech-to-Speech** | **0đ – 200k** | **Cao** (giữ cảm xúc người thật, ẩn giọng gốc) | **Cao** | Rất tốt nếu không muốn người quen nhận ra giọng thật. |
| **C. TTS tiếng Việt cảm xúc cao** *(ElevenLabs / Vbee / nền tảng trả phí có quyền thương mại)* | **200k–500k/tháng** (tốn đều mỗi tháng) | Trung bình – Khá (tốn công chỉnh dấu câu & regen) | Trung bình (dễ bị đánh giá mass-produced nếu đều giọng) | Chỉ chọn nếu thực sự không thể tự thu âm; dồn ngân sách vào 1 công cụ tốt thay vì TTS free. |

### 6.2. Hình ảnh tối giản nhưng nhất quán (Consistency > Quantity)

- **Nguyên tắc POV / Không cận mặt:** Thiết kế toàn bộ hình ảnh theo góc nhìn thứ nhất (hành lang tối, cánh cửa sắt, đèn đường hắt mưa, bàn trực ca, bản vẽ cũ, bóng lưng khuất sáng). **Tránh vẽ cận mặt nhân vật chính lặp lại ở nhiều cảnh** để không dính lỗi sai mặt đặc trưng của AI.
- **Số lượng hợp lý cho video dài 10–15 phút:** Chỉ cần **3–5 khung hình chủ đạo chất lượng cao** (mỗi cảnh chính 1 ảnh) + 1 ảnh thumbnail thiết kế kỹ riêng.
- **Tạo cảm giác "sống" với chi phí 0đ:** Gắn chuyển động chậm (slow zoom 100% → 108% trong 20–30 giây), phủ lớp overlay mưa nhẹ/nhiễu phim/ánh đèn thở, và chuyển cảnh fade đen mềm mại thay vì cắt giật.
- **Phụ đề:** YouTube dài kể chuyện tiếng Việt cho người Việt **không bắt buộc chèn chữ cứng (hardsub) to giữa màn hình** (dễ làm rối ảnh đẹp và tốn thêm 45–60 phút căn chỉnh). Nếu muốn hỗ trợ người nghe tắt tiếng, chỉ cần tải file `.srt` làm phụ đề tùy chọn (CC).

### 6.3. Sound Design (Công thức trộn âm chuẩn cho truyện đêm)

Tạo sẵn 1 **Project Template** trong DaVinci Resolve / CapCut / Shotcut với 4 track âm thanh cố định ngay từ Tập 1 để Tập 2 trở đi chỉ việc kéo thả:
- **Track 1 — Giọng kể (Voice):** EQ cắt trầm dưới 80Hz, nén nhẹ (Compressor), mức âm lượng ổn định quanh **-14 đến -16 LUFS** (peak khoảng -3dB), rõ ràng khi nghe bằng loa điện thoại lẫn tai nghe.
- **Track 2 — Nhạc nền (Dark Ambient / Drone):** Nhạc không lời, nhịp chậm, luôn đặt thấp hơn giọng kể từ **-22dB đến -26dB** để tuyệt đối không át lời.
- **Track 3 — Âm thanh nền không gian (Ambience):** Tiếng mưa rào nhẹ, gió đêm, tiếng quạt/đèn huỳnh quang rè cực nhỏ (**-28dB đến -32dB**) giúp người nghe chìm vào không gian.
- **Track 4 — Điểm nhấn (SFX):** Tiếng bước chân, gõ cửa, khóa mở, nhịp tim đập ở mức **-14dB đến -18dB**; **tắt toàn bộ nhạc nền 1–1,5 giây trước cú ngoặt lớn** để tạo khoảng lặng thót tim.

### 6.4. Thời gian sản xuất thực tế (Ước tính trung thực)

| Công đoạn | Tập 1–2 (Làm quen + dựng Template) | Tập 3+ (Đã có Template & Ban List) |
|---|---|---|
| Chốt Packaging (Title + Thumb concept) | 45–60 phút | 30–45 phút |
| Beat Sheet + Viết AI theo phân đoạn | 90–120 phút | 60–90 phút |
| Audio Pass (đọc to, sửa văn nói, gắn cue SFX) | 45–60 phút | 30–45 phút |
| Thu giọng / Xử lý âm thanh sạch (hoặc làm TTS) | 60–120 phút | 45–75 phút |
| Tạo 3–5 ảnh POV + làm Thumbnail riêng | 60–90 phút | 40–60 phút |
| Dựng phim + Sound Design trên Template | 120–180 phút | 45–75 phút |
| Xuất file, QA 10 phút, đăng & điền `tracker.csv` | 30–45 phút | 20–30 phút |
| **Tổng thời gian thực tế** | **7,5 – 11 giờ** | **4,5 – 7 giờ** |

### 6.5. Chiến lược phân phối & tăng tốc 4.000 giờ xem

1. **Tháng 1 (Tập 1–4):** Tập trung 100% vào **YouTube video dài (10–15 phút)**, tạo sẵn **Playlist** ngay từ tập 2 và gắn End Screen dẫn sang tập trước/sau.
2. **Đòn bẩy Compilation (Từ sau Tập 4–5):** Ghép 4–5 tập cùng thế giới/chủ đề thành **1 video Tổng hợp trọn mùa dài 45–60 phút** (*"Trọn bộ Nghe Đêm — Không làm gián đoạn"*), thêm 1 phần giới thiệu 20 giây mới + âm chuyển cảnh mượt giữa các tập. Đây là nguồn kéo Watch Time hiệu quả nhất cho kênh truyện mới.
3. **Tháng 2+ (Mở rộng video dọc nếu còn dư sức):** Viết riêng **mini-story 45–60 giây** (1 tình huống kỳ lạ trọn vẹn hoặc đọc "5 quy tắc sống sót"), đổi hình/zoom mỗi 2–4 giây, có hardsub to rõ, đăng từ file master sạch không dính watermark lên YouTube Shorts / TikTok / Facebook Reels.

---

## 7. Đo lường đúng giai đoạn (Chống ngộ nhận cỡ mẫu nhỏ)

### 7.1. Nguyên tắc đọc số liệu theo hai ngưỡng

- **Ngưỡng 1 — Tập 1 đến Tập 5 (hoặc dưới 1.000 impressions/video):**
  - **Không dùng CTR hay Retention để kết luận tri thức đúng/sai** (cỡ mẫu quá nhỏ, rất nhiễu).
  - Đo 3 thứ thực chất: (1) Tổng giờ sản xuất & khâu tốn sức nhất; (2) Tự mở video nghe lại bằng điện thoại lúc đêm khuya — *bạn có thực sự muốn nghe hết không?*; (3) Phản hồi định tính từ bình luận/tỷ lệ thích.
- **Ngưỡng 2 — Tập 6 trở đi (khi video đạt ≥1.000 impressions sau 7 ngày):**
  - **CTR yếu** (so với trung vị kênh) → Vấn đề nằm ở **Packaging** (Tiêu đề/Thumbnail/Ý tưởng). Có thể dùng tính năng **Test & Compare Thumbnail** chính thức của YouTube nếu tài khoản đã mở.
  - **Retention 30 giây đầu tụt dốc mạnh** → Vấn đề nằm ở **Hook không khớp tiêu đề** hoặc **Giọng đọc kém tự nhiên**.
  - **30 giây đầu tốt nhưng rớt sâu ở phút 3–6** → Vấn đề nằm ở **Pacing chậm / đoạn chuyển cảnh nhàm / thiếu SFX giữ nhịp**.
  - **Returning viewers & Comment tăng** → Kênh đang hình thành khán giả trung thành; giữ nguyên phong cách giọng & thế giới quan.

### 7.2. Nhịp review gọn (30 phút cuối mỗi tuần)

1. Cập nhật số liệu 7 ngày (và 28 ngày cho tập cũ) vào [04_tracker.csv](file:///C:/AI-CONTENT/studio/04_tracker.csv).
2. Ghi đúng **1 bài học quan trọng nhất** rút ra từ tập gần nhất vào [02_playbook.md](file:///C:/AI-CONTENT/studio/02_playbook.md) (thêm vào Ban List hoặc sửa khung Beat Sheet).
3. Chọn **tối đa 1–2 điều chỉnh** cho tập kế tiếp để biết rõ thay đổi nào thật sự tạo khác biệt.

---

## 8. Ngân sách thực chiến 0–500.000 VNĐ & Bài toán doanh thu

### 8.1. Hai phương án phân bổ ngân sách thông minh hơn

Thay vì chia vụn 500k VNĐ cho nhiều thuê bao hàng tháng (dễ phát sinh chi phí định kỳ khi chưa có doanh thu), hãy chọn 1 trong 2 kịch bản:

| Phương án | Phân bổ cụ thể | Tổng chi | Ghi chú vận hành |
|---|---|---:|---|
| **Kịch bản 1: 0đ tuyệt đối (Khuyên dùng 2 tuần đầu)** | Tự thu điện thoại + Adobe Podcast Enhance (free) + Audacity + DaVinci Resolve/Shotcut + ảnh từ công cụ có điều khoản thương mại rõ ràng | **0đ** | Chứng minh mình làm nổi 3 tập trọn vẹn trước khi bỏ bất kỳ đồng nào. |
| **Kịch bản 2: Đầu tư 1 lần cho nút thắt giọng đọc** | Mua **1 micro thu âm cài áo/condenser phổ thông** (250k–350k VNĐ — dùng lâu dài nhiều năm, chi phí cận biên 0đ/tập) + 150k dự phòng | **350k–500k** *(1 lần)* | Tốt hơn hẳn việc trả 200k/tháng tiền TTS vì không tốn phí lặp lại và giọng thật an toàn YPP. |

*(Nếu bắt buộc dùng TTS thay vì tự thu, dồn 300k–400k vào duy nhất 1 nền tảng TTS tiếng Việt chất lượng tốt có giấy phép thương mại, không mua thêm gói AI ảnh/nhạc nếu chưa cần.)*

### 8.2. Thực tế doanh thu & nguồn thu bổ trợ

- Giữ nguyên sự tỉnh táo của v1: **dự trù doanh thu = 0đ trong ít nhất 60–90 ngày đầu** (chưa đủ điều kiện YPP 1.000 sub + 4.000 giờ xem công khai, hoặc đang chờ duyệt).
- Kịch bản minh họa quảng cáo video dài sau khi được duyệt YPP (giả định RPM tại VN dao động khoảng 5.000đ–20.000đ / 1.000 lượt xem tùy độ dài >8 phút và độ tuổi khán giả — chỉ mang tính tham khảo, không cam kết):
  - 50.000 view/tháng × 10.000đ RPM = **500.000đ/tháng** (hòa vốn chi phí tiền mặt 1 lần).
  - 200.000 view/tháng × 12.000đ RPM = **2.400.000đ/tháng** (bắt đầu bù một phần giờ công).
- **Hướng nâng giá trị dài hạn (sau 90 ngày nếu kênh có fan):**
  1. Kênh phụ **tiếng Anh** tái sử dụng chính kịch bản gốc đã chứng minh hiệu quả ở VN (thị trường EN có RPM cao hơn nhiều lần, nhưng đòi hỏi bản dịch tự nhiên và giọng EN thật tốt).
  2. Hội viên YouTube (nghe trước tập mới, tuyển tập không quảng cáo), sách nói/ebook nguyên bản, hoặc tài trợ phù hợp.

---

## 9. Lộ trình 7 ngày đầu tiên & 90 ngày có điểm dừng

### 9.1. Kế hoạch hành động 7 ngày đầu (Mục tiêu: Đăng xong Pilot #1)

| Ngày | Việc làm cụ thể | Đầu ra xong việc |
|---|---|---|
| **Ngày 1–2** | Soi 5 kênh truyện bí ẩn/kinh dị nhỏ-vừa VN (lọc Outlier + đọc Top Comments) → ghi vào `01_research_outliers.md` → cập nhật `02_playbook.md` | 5 phân tích gọn + Playbook có danh sách điểm yếu của đối thủ |
| **Ngày 3** | Khóa `03_brand_kit_rights.md` (chọn 1 font, 1 kho nhạc/SFX sạch, phong cách hình POV). Sinh 10 Packaging → chốt 1 Packaging mạnh nhất + Beat Sheet 10–12 phút | `EP001/brief_and_script.md` có Packaging + Beat Sheet |
| **Ngày 4** | Dùng AI viết nháp từng phân đoạn theo Few-Shot + Ban List → **tự đọc to toàn bộ (Audio Pass)** sửa thành văn nói & gắn cue SFX | Kịch bản 1.800–2.000 từ đọc trơn tru |
| **Ngày 5** | Thu giọng thật (hoặc test TTS) + lọc ồn sạch; tạo 3–5 ảnh POV nhất quán + 1 ảnh Thumbnail | File WAV sạch + 4–6 ảnh đồng bộ |
| **Ngày 6** | Dựng phim + làm Sound Design + lưu lại **Project Template** chuẩn 4 track âm thanh | Bản master MP4 16:9 + Template dùng lại |
| **Ngày 7** | QA nghe thử bằng tai nghe & loa điện thoại → Đăng YouTube → Ghi thời gian/chi phí thật vào `04_tracker.csv` | **Pilot #1 đã xuất bản** |

### 9.2. Lộ trình 90 ngày với cổng quyết định rõ ràng

- **Ngày 1–30 (Xây cơ bắp vận hành):** Đăng **4 tập dài (10–15 phút)** (1 tập/tuần để đảm bảo chất lượng giọng & kịch bản).
  - *Cổng Ngày 30:* Bạn có rút được thời gian sản xuất xuống dưới 6–7 giờ/tập và hài lòng khi tự nghe lại sản phẩm không? Nếu chưa → tinh gọn khâu dựng/giọng, **không mua thêm công cụ**.
- **Ngày 31–60 (Tối ưu Packaging & Kéo giờ xem):** Đăng thêm **4–6 tập dài + 1 video Compilation 45–60 phút**. Bắt đầu tối ưu dựa trên CTR & Retention 30s của các tập đã có ≥1.000 impressions.
  - *Cổng Ngày 60:* Có ít nhất 1–2 tập đạt tín hiệu khán giả tốt hơn rõ rệt mức trung vị kênh (hoặc có khán giả quay lại bình luận mong tập mới) không? Nếu tất cả đều phẳng lặng → kiểm tra lại ngách/Packaging mạnh tay (thử 1 hướng ngách mới trong 3 tập).
- **Ngày 61–90 (Tăng tốc hoặc Dừng có kỷ luật):** Duy trì chuỗi hiệu quả nhất; nếu còn dư sức mới mở nhánh **mini-story 45–60s** cho Shorts/TikTok/Reels hoặc cân nhắc tự động hóa bước lặp lại.
  - *Cổng Ngày 90:* Tiếp tục nếu thấy đà tăng trưởng quan sát được và sức lực/chi phí bền vững; nếu không → tạm dừng hoặc chuyển hướng, không đốt chi phí chìm.

---

## 10. Bộ Prompt thực chiến (5 bước chuyên biệt + Story Critic)

> Nguyên tắc dùng: **Không gộp nhiều nhiệm vụ vào 1 prompt.** Chạy từng bước độc lập, người vận hành tự chọn phương án tốt nhất giữa các bước.

### Prompt 1 — Khai thác Outlier & Comment Mining

```text
Vai trò: nhà nghiên cứu khán giả YouTube ngách truyện kể tiếng Việt.
Chỉ dựa trên thông tin tôi cung cấp (tiêu đề, mô tả ngắn, ghi chú quan sát và các bình luận thực tế của người xem), tuyệt đối không bịa thêm nội dung chưa được cung cấp.

Hãy phân tích ngắn gọn:
1. Lời hứa khiến người lạ bấm vào (từ tiêu đề/bối cảnh) là gì?
2. Khán giả trong phần bình luận khen cụ thể điều gì (cảm xúc, tình tiết, giọng, âm thanh)?
3. Khán giả chê hoặc khó chịu điều gì? (Chuyển thành "cơ hội làm tốt hơn" cho kênh của tôi).
4. Rút ra tối đa 2 quy tắc áp dụng cụ thể (tránh câu chung chung như "tạo sự tò mò").

[DÁN METADATA + GHI CHÚ + 20-30 BÌNH LUẬN THẬT]
```

### Prompt 2 — Packaging First (Chốt Tiêu đề + Thumbnail trước kịch bản)

```text
Vai trò: chuyên gia đóng gói nội dung YouTube cho kênh kể chuyện hư cấu không lộ mặt (khán giả Việt Nam nghe buổi tối).
Ngách: [ví dụ: bí ẩn đô thị / quy tắc quái đàm bối cảnh Việt Nam].
Yêu cầu: Tạo 10 ý tưởng Packaging hoàn toàn nguyên bản (không lấy lại nhân vật/tình tiết từ tác phẩm cụ thể nào).

Với mỗi ý tưởng, trả về đúng 4 dòng:
- Tiêu đề (tối đa 75 ký tự, đời thường, gây tò mò trong 2 giây, không mùi tiểu thuyết dịch)
- Thumbnail (chỉ mô tả 1 khung cảnh POV/đồ vật + tối đa 3 chữ ngắn nếu cần)
- Hook 15 giây đầu (1–2 câu văn nói khẳng định ngay lời hứa tiêu đề)
- Lõi xung đột & cái giá nhân vật phải trả (1 câu)

Tránh dùng các kiểu đặt tên trừu tượng chung chung.
[DÁN CÁC BỐI CẢNH ĐỜI THỰC MUỐN KHAI THÁC]
```

### Prompt 3 — Lập Beat Sheet nhịp 10–12 phút

```text
Vai trò: biên kịch truyện audio kịch tính.
Dựa trên Packaging đã chọn dưới đây, hãy lập dàn ý theo nhịp thời lượng cho tập dài 10–12 phút (~1.900 từ), kể ở ngôi thứ nhất (POV):

1. 0:00–0:30 (Hook): Vào thẳng bất thường/lời cảnh báo khớp 100% tiêu đề.
2. 0:30–2:30 (Neo đời thực + Dấu hiệu #1): Chi tiết giác quan quen thuộc ở VN + dấu hiệu lệch chuẩn đầu tiên.
3. 2:30–6:00 (Leo thang + Quy luật): 2 thử nghiệm giải thích hợp lý bị phá vỡ → quy luật lộ diện.
4. 6:00–9:30 (Trả giá + Cú ngoặt): Nhân vật buộc phải chọn đánh đổi → cú ngoặt hợp logic (chỉ rõ manh mối đã gieo ở phần 2 hoặc 3).
5. 9:30–11:30 (Kết + Dư âm): Giải quyết gọn xung đột chính, chừa 1 câu/chi tiết ám ảnh cuối cùng, không thuyết giáo.

Kiểm tra lỗ hổng logic trước khi trả lời.
[DÁN PACKAGING ĐÃ CHỌN + STORY BIBLE NẾU CÓ]
```

### Prompt 4 — Viết từng phân đoạn (Few-Shot + Ban List tiếng Việt)

```text
Vai trò: người kể chuyện tiếng Việt tự nhiên, chuyên viết kịch bản nghe bằng tai (audio storytelling).
Hãy viết ĐÚNG phần [ghi rõ phần, VD: Phần 1 & 2, khoảng 450 từ] dựa trên Beat Sheet dưới đây.

Yêu cầu văn phong bắt buộc:
- Văn nói tự nhiên, câu ngắn (ưu tiên dưới 22 từ/câu), có nhịp ngắt thở, dễ đọc to thành tiếng.
- Tập trung chi tiết cụ thể (âm thanh, ánh sáng, nhiệt độ, thói quen đời thường) thay vì tả cảm xúc trừu tượng.
- CẤM dùng các cụm từ sáo rỗng sau: [DÁN BAN LIST TỪ 02_playbook.md].
- Học theo nhịp văn của đoạn mẫu sau (chỉ học nhịp điệu, không chép nội dung):
[DÁN ĐOẠN VĂN MẪU 150-200 TỪ TỪ 02_playbook.md]

[DÁN BEAT SHEET + TÓM TẮT ĐOẠN TRƯỚC NẾU ĐANG VIẾT PHẦN 3-5]
```

### Prompt 5 — Audio Pass (Chuyển văn nói + Gắn cue âm thanh & QA nguyên bản)

```text
Vai trò: đạo diễn âm thanh và biên tập viên bản thảo audio.
Rà soát bản nháp kịch bản dưới đây và thực hiện 4 việc:
1. Chỉ ra các câu văn quá dài, cứng kiểu dịch thuật, hoặc cụm từ bị lặp nhiều lần → đề xuất câu thay thế theo văn nói tự nhiên hơn.
2. Đề xuất vị trí chèn dấu nghỉ [NGHỈ 1s / 1.5s] và cue âm thanh tối giản [AMBIENCE], [SFX], [NHẠC TẮT] để tăng độ rợn/nhịp kịch tính (không lạm dụng quá nhiều SFX).
3. Kiểm tra logic: phần kết có trả trọn lời hứa của tiêu đề và khớp các chi tiết đã gieo ở đầu không?
4. Đánh dấu bất kỳ đoạn nào có rủi ro giống mô-típ quá đặc trưng của tác phẩm nổi tiếng hoặc gây nhầm lẫn là tin tức có thật.

[DÁN TIÊU ĐỀ + KỊCH BẢN ĐẦY ĐỦ]
```

---

### Prompt 6 — Story Critic & Logic Validator (chạy trước Prompt 5)

```text
Vai trò: biên tập viên truyện audio độc lập, khó tính, không tâng bốc.
Đọc title, hook, beat sheet, quy luật thế giới và bản kịch bản đầy đủ.
Không tự bịa dữ liệu khán giả, không chấm retention giả thành dữ liệu thật.

1. Nhận xét trải nghiệm người nghe: điểm muốn nghe tiếp, khoảng trũng, chi tiết
   dễ đoán, câu hỏi bỏ ngỏ; dẫn vị trí hoặc chi tiết ngắn từ chính bản nháp.
2. Chấm từng tiêu chí 0–10: packaging/hook, pacing, logic, luật, nhân vật,
   cao trào/twist, kết thúc, văn nói/audio, tính nguyên bản. Giải thích.
3. Lập timeline theo thời điểm/sự kiện; bảng nhân vật biết gì, đồ vật ở đâu;
   bảng quy tắc–điều kiện–hậu quả–vai trò trong lời giải.
4. Lập bảng lời hứa/bí ẩn–manh mối–payoff. Đánh dấu chưa giải quyết hoặc twist
   thiếu căn cứ. Kiểm tra động cơ và lựa chọn của nhân vật.
5. Liệt kê lỗi Critical/Major/Minor, bằng chứng, cách sửa và đoạn bị ảnh hưởng.
   Giữ những phần đã tốt. Không biến tình tiết nguy hiểm thành hướng dẫn thực tế.
6. Nếu được yêu cầu sửa, viết lại theo thứ tự ưu tiên, rà lại toàn văn và tự
   phản biện lần nữa. Không tự phê duyệt. Xuất kết luận PASS/REVISE theo cổng
   chất lượng; mọi điểm số chỉ là nhận định biên tập.
7. Đề xuất tối đa 1–3 bài học tái sử dụng (ID mới hoặc MERGE với thẻ cũ);
   phân biệt quan sát, nhận định và kết quả thử nghiệm thực tế.

[DÁN TITLE + BEAT SHEET + STORY BIBLE + KỊCH BẢN + PLAYBOOK LIÊN QUAN]
```

---

## 11. Checklist xuất bản nhanh (10 phút trước khi bấm đăng)

- [ ] **Nguyên bản & Hư cấu:** Tác phẩm tự biên tập thực chất, không chép nhân vật/lời thoại/chuỗi cảnh từ nguồn khác; đã ghi rõ là truyện hư cấu.
- [ ] **Khớp lời hứa:** 30 giây đầu xác nhận ngay nội dung tiêu đề, không câu view sai sự thật.
- [ ] **Story Critic & Logic Validator:** Đã phản biện độc lập, giải quyết lỗi Critical/Major, rà timeline/quy luật/manh mối/payoff và duyệt bản sửa trước khi tạo audio/ảnh.
- [ ] **Thời lượng thật:** Đã đọc thử hoặc render giọng đọc để đo thời lượng; không chỉ ước tính từ số đơn vị tách bằng khoảng trắng.
- [ ] **Kiểm tra tai nghe & loa điện thoại:** Nghe thử phút đầu, đoạn cao trào và đoạn kết — giọng rõ, không vỡ tiếng, nhạc nền không át lời.
- [ ] **Hình ảnh & Thumbnail:** Xem ảnh thumbnail ở kích thước thu nhỏ (như trên màn hình điện thoại) — vẫn nhìn rõ chủ thể và đọc được chữ trong 2 giây.
- [ ] **Quyền tài sản & Nhãn AI:** Toàn bộ tài sản nằm trong danh sách sạch ở [03_brand_kit_rights.md](file:///C:/AI-CONTENT/studio/03_brand_kit_rights.md) (hoặc đã ghi ngoại lệ); kiểm tra mục khai báo nội dung AI của YouTube nếu có yếu tố mô phỏng thực tế.
- [ ] **Ghi sổ vận hành:** Tạo 1 dòng mới trong [04_tracker.csv](file:///C:/AI-CONTENT/studio/04_tracker.csv) (ngày đăng, tổng giờ làm, chi phí thực tế).

---

## Nguồn chính sách đối chiếu (cập nhật tham chiếu từ v1.0)

- [Văn bản hợp nhất Luật Sở hữu trí tuệ Việt Nam, Công báo 06/10/2026](https://congbaocdn.chinhphu.vn/180507251028987904/2026/10/6/470657-1791273236_v1_1791273883_signed.pdf) — Điều 15 và quy định tác phẩm phái sinh.
- [US Copyright Office: Copyright FAQ](https://www.copyright.gov/help/faq/faq-general.html) — phân biệt ý tưởng và biểu đạt sáng tạo.
- [YouTube: Chính sách kiếm tiền của kênh](https://support.google.com/youtube/answer/1311392) — tính nguyên bản, nội dung lặp lại và tái sử dụng.
- [YouTube: Khai báo nội dung AI](https://support.google.com/youtube/answer/14328491).
- [YouTube: Điều kiện tham gia YPP](https://support.google.com/youtube/answer/72851) và [YPP mở rộng](https://support.google.com/youtube/answer/13429240).
- [YouTube: Audio Library](https://support.google.com/youtube/answer/3376882) — lưu ý điều kiện ghi công và phạm vi sử dụng ngoài YouTube.
- [Meta: Rewarding Original Creators on Facebook, 2026](https://about.fb.com/news/2026/03/rewarding-original-creators-on-facebook/) và [Creator Fast Track, 2026](https://about.fb.com/news/2026/03/creator-fast-track-grow-your-audience-earn-money-on-facebook/).
- [TikTok: Creator Rewards Program](https://support.tiktok.com/en/business-and-creator/creator-rewards-program/how-is-the-creator-rewards-program-different-from-the-tiktok-creator-fund).
