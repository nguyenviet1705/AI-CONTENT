# 01 — Nghiên Cứu Outlier & Comment Mining

> Quy tắc từ `AI_Content_Studio_Knowledge_Base_v2.md`:
> - Chỉ phân tích **5–8 video mục tiêu** (70% tiếng Việt, 30% Trung/Anh).
> - **Tiêu chí Outlier:** `Views / Sub kênh ≥ 3x` trong 12 tháng gần nhất + so sánh với 2 video view thấp của *cùng kênh*.
> - **Tuyệt đối không** tải lậu hay chép kịch bản gốc có bản quyền; chỉ lưu link, metadata công khai, nhận xét *Most Replayed* và tổng hợp *Top 30–50 Comments*.
> - **Mẹo tự động hóa:** Trong notebook `NB02_Horror_Original_Studio.ipynb`, bạn chỉ cần dán danh sách URL YouTube vào Bước 1 — Colab sẽ tự kéo metadata + Top 50 bình luận thật và tạo sẵn prompt để dán vào ChatGPT phân tích rồi ghi vào file này!

---

## Danh sách mẫu đang theo dõi

| Mã | Ngôn ngữ | Link / Kênh | Sub kênh | Views video | Tỷ lệ Views/Sub | Độ dài | Ghi chú nhanh |
|---|---|---|---:|---:|---:|---|---|
| OUT-01 | VI | *(dán link)* | NA | NA | NA | NA | Outlier #1 |
| OUT-02 | VI | *(dán link)* | NA | NA | NA | NA | Outlier #2 |
| OUT-03 | VI | *(dán link)* | NA | NA | NA | NA | Video view thấp cùng kênh (đối chứng) |
| OUT-04 | ZH/EN | *(dán link)* | NA | NA | NA | NA | Tham khảo cấu trúc twist / quy tắc |

---

## Mẫu phiếu phân tích (15 phút/video — dán kết quả từ ChatGPT Prompt 1)

### [OUT-01] Tiêu đề video tham khảo
- **Link:** `https://...`
- **Ngày thu thập:** `YYYY-MM-DD`
- **Packaging (Tiêu đề + Bố cục Thumbnail + Lời hứa 1 câu):**
  - Tiêu đề: ...
  - Thumbnail: ...
  - Lời hứa 2 giây: ...
- **Đỉnh `Most Replayed` (phút:giây & kỹ thuật vừa dùng):**
  - `00:00` → ...
- **Top 30–50 Bình luận (Comment Mining):**
  - *Khán giả khen / nổi da gà vì:* ...
  - *Khán giả chê / khó chịu (Cơ hội làm tốt hơn của ta):* ...
  - *Câu hỏi / suy đoán (Gợi ý ý tưởng tập mới):* ...
- **Tối đa 2 quy tắc rút ra để chuyển sang `02_playbook.md`:**
  1. ...
  2. ...
