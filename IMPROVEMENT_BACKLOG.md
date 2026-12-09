# Backlog triển khai sau review

**Ngày cập nhật** 09/12/2026 · **Trạng thái** Sẵn sàng giao các mục `S1A` và `S1B`. 18 mã Axx giữ nguyên theo báo cáo audit. Nhóm triển khai, test T01–T12, thực nghiệm E1–E6 và trạng thái U01–U05 được định nghĩa trong [kế hoạch đã review](IMPLEMENTATION_PLAN.md). Bảng này dùng để chọn việc tiếp theo, còn [baseline](QUALITY_BASELINE.md) dùng để so giao phẩm.

## Việc theo thứ tự triển khai

| Thứ tự | Backlog và nhóm | Ưu tiên | Phạm vi và điều kiện đóng |
|---|---|---|---|
| 1 | **B06a · Master an toàn** `S1A` · A12, phần A17 | **P0** | Stage trong thư mục đích, check stream và replace từng master. T01–T02 qua cho NB01/02/03. Kill/lỗi probe/lỗi publish không phá MP4 trước đó; first-run lỗi không tạo master thành công. |
| 2 | **B01 · Resume và fingerprint** `S1B` · A01, A02 | **P0** | Fingerprint theo stage và tích hợp vào mọi nhánh cache liên quan. Đọc checkpoint cũ, một writer mỗi job, kiểm artifact đủ theo bước. T03 và E1 theo môi trường công bố; warm hit giữ reuse. |
| 3 | **B11a · Regression CPU tối thiểu** `S1A` → `S2` · A01, A02, A12, A17 | **P0, cùng bản sửa** | Bộ lệnh chạy local, assert lỗi trước/sau, test đưa vào đường chạy notebook và validation FFmpeg. Đính log, hash, MP4/SRT hoặc lỗi parse mong đợi. Không đợi CI từ xa. |
| 4 | **B02a/B03a · Pilot Horror** `S2` · A07, A10 | **P1** | Validator thẻ, hợp đồng TTS, timeline tuyệt đối và clip theo frame count. T04/T05 qua; lặp cảnh A–B–A đúng mốc, cue/SFX/mute phù hợp. |
| 5 | **B04a/B08a/B10 · Preview và giao phẩm Horror** `S2` · A08, A14, A16 | **P1** | Preview CPU tách job/master; provenance ảnh rõ, cảnh fallback chặn master, nhãn quyền dùng câu chữ kiểm chứng được. T06 qua, người duyệt nhận đúng file và ghi nhận kiểm tra nguồn/đầu ra. |
| 6 | **B05 · QA âm thanh đo hậu AAC** `Q1` · A06 | **P1** | Đo LUFS-I/dBTP tại pilot, chuẩn dùng chung theo profile, T09 qua. Preset và limiter chỉ đổi theo E3, nghe A/B có số đo. Có thể chạy cùng S2. |
| 7 | **B02b/B03b/B04b/B08b · Remake** `S3` · A03, A04, A05, A14, A15 | **P1** | Chọn đúng video và bộ cue, phát hiện phần thiếu/trùng, giữ lời trong ngân sách hold, check hai track, ROI theo nguồn và ASS theo attempt. T07–T08 qua; ngưỡng vận hành được đánh giá theo E2. |
| 8 | **B02c/B03c/B04c/B08c · Audiobook** `S4` · A09, A14, A15, A18 | **P1 cho bảo toàn văn bản; P2 cho pad/chữ** | T10 qua với EPUB/PDF/URL và source rõ ràng. Xác nhận `A_still` 1 fps cùng duration theo ngưỡng đề xuất và badge không mất chữ trên fixture thực tế. Làm từng PR nhỏ. |
| 9 | **B06b · Compilation** `S4` · A12 | **P1** | T11 qua. Đủ tập, đã check stream, chương đúng mốc; báo lỗi thiếu/khác kiểu và cho tạo lại sidecar khi cần. Re-encode lệch format chỉ xem xét nếu có nhu cầu từ các tập thực. |
| 10 | **B07 · Môi trường và cấu hình** `R1` · A13, A17 | **P2** | Log đúng preset hiệu lực, dependency/encoder và preflight thiếu executable/filter. Smoke runtime sạch; tài liệu khớp giá trị hiện tại. Hoãn đổi nguồn mặc định sang YAML nếu chưa có contract tương thích notebook. |
| 11 | **B09 · Hiệu năng đo được** `R1` · A11 | **P2** | T12 và E5 có peak RSS/wall/subprocess trước/sau. Ưu tiên một thay đổi nhỏ có giá trị đo được; streaming hoặc FX theo chương chỉ khi nhánh nhỏ chưa đáp ứng. |
| 12 | **B04d · Màu sóng âm** `R1` · bổ sung của Agent 1 | **P3** | E6 kiểm chứng `draw=full` ở kích thước thật và colormap mong muốn; audio master, FPS và timing giữ hợp đồng. |

## Kiểm chứng môi trường chạy riêng

**B11b, U01–U05** Chạy smoke Colab/Drive sớm ngay khi S1A/S1B có thể thử ở runtime đích. Pilot NB02 là mốc đầu tiên; các thực nghiệm ASR/Demucs/Web, SDXL, GPU batch/clone, Kaggle và job dài chỉ chặn tuyên bố hỗ trợ tương ứng. Báo từng nhánh `PASS`, `FAIL` hoặc `NOT VERIFIED`. Tránh lấy benchmark local INT8 hoặc ca lệnh FFmpeg tối giản thay cho nghiệm thu notebook cloud.

## Hoãn hoặc bỏ khỏi phạm vi hiện tại

| Đề xuất ban đầu | Quyết định và điều kiện xem lại |
|---|---|
| TTL lockfile trên Drive, DAG scheduler, cache chia hash từng chunk mọi luồng | Bỏ TTL tự thu hồi và scheduler khỏi P0. Hoãn cache từng chunk tới khi E1 cho thấy rebuild cấp stage tốn chi phí đáng kể. |
| Tự transcode clip compilation lệch thông số, tự retry CPU mọi lỗi có `nvenc`, timeout 30 phút cho tất cả job | Preflight và lỗi actionable trước. Chỉ thêm chính sách cụ thể sau test trên lỗi encoder có phân loại hoặc khi có bộ clip thực sự cần normalize. |
| Nạp YAML làm mặc định mới, bootstrap chung cả runtime, OCR và resampling đa backend | Giữ hành vi hiện tại, sửa lỗi đã tái hiện. Mở lại từng việc nếu dependency, PDF scan hay backend mới là nhu cầu được xác nhận. |
| Chuẩn hóa mọi nhạc về −20 LUFS, 2-pass bắt buộc, đổi prompt/CFG trước khi so ảnh | QA read-only trước, sau đó chọn can thiệp nhỏ qua E3/E4. |
| Dồn FX theo chương, streaming toàn bộ và chuyển scratch sang `/tmp` diện rộng | Chỉ đưa vào sau số đo E5. Các checkpoint đã commit phải sống qua ngắt phiên. |
| UI duyệt nhiều vai trò và release manifest trùng nội dung checkpoint | Dùng tóm tắt giao phẩm liên kết file thật và ghi chú duyệt. Chỉ bổ sung nhiều cấp nếu quy trình vận hành thực sự cần. |

**Bàn giao mỗi nhóm** Ghi ca đỏ trước, lệnh và runtime, ca xanh sau, artifact trước/sau và giới hạn chưa kiểm. Đóng mục theo acceptance criteria tương ứng trong kế hoạch, rồi Agent 2 kiểm lại độc lập trước khi chuyển sang mục có phụ thuộc. Workspace hiện chưa có `.git`; lưu diff hoặc snapshot rõ phiên bản nếu triển khai trực tiếp tại đây.
