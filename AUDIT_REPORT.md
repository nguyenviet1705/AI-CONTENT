# Kiểm toán độc lập AI Content Studio

**Ngày kiểm toán** 09/12/2026, giờ Việt Nam  
**Phạm vi** Ba notebook Colab, `studio_core`, preset, asset dựng hình, tài liệu vận hành và giao diện VieNeuTTS Windows được đóng gói kèm.  
**Quyết định** Chưa đạt điều kiện giao workflow cho người vận hành để xuất bản không giám sát. Có thể dùng bản hiện tại để chạy pilot có kiểm tra thủ công từng đầu ra.

**18 phát hiện, gồm 3 P0.** Đổi bản dịch hoặc kịch bản có thể vẫn dùng giọng cũ; checkpoint chấp nhận WAV hỏng và có thể mất cập nhật khi ghi; dừng FFmpeg đã làm bản sao MP4 hợp lệ ở đường dẫn đích trở thành file 0 byte. Ở Remake 9:16, chữ cứng trên clip nguồn ngang vẫn đọc rõ dù chọn `blur_bottom`. Một ca Remake khác xuất 16 giây audio và 14 giây video. Các MP4 kiểm thử bằng giọng thật, khung hình và số đo nằm trong [QUALITY_BASELINE.md](QUALITY_BASELINE.md). Thứ tự xử lý nằm trong [IMPROVEMENT_BACKLOG.md](IMPROVEMENT_BACKLOG.md).

## Phạm vi và phương pháp

- **NB01 Remake** nhận video, trích audio, chép lời Hoa ngữ, xuất prompt, nhập SRT/JSON Việt, tạo giọng, xếp timeline, duck nhạc và xuất MP4/SRT. Ca nội bộ chạy từ file video kiểm thử và SRT Việt đã chuẩn bị đến mux, gồm cả khung ngang và dọc.
- **NB02 Horror** xuất prompt, nhận kịch bản có thẻ đạo diễn, dựng timeline theo mẫu âm thanh, tạo hình và thumbnail, trộn bốn track, xuất MP4/SRT, ghép tập. Ca nội bộ đi qua các cell từ prompt đến MP4 bằng kịch bản demo và ảnh fallback của chính notebook.
- **NB03 Audiobook** nhận sách, tách chương và lời thoại, nối giọng/nghỉ/chuông, mix, xuất poster, hai template video và bộ upload. Ca nội bộ dùng sách demo có hai chương.
- **Kiến trúc** lõi chia module khá rõ, có font tiếng Việt đi kèm, dùng FFmpeg chung, fallback encoder và file checkpoint theo job. Các quyết định nghiệp vụ, quan hệ phụ thuộc và tên artifact vẫn dàn trải giữa notebook và thư viện. Việc chạy lại cell phụ thuộc biến trong phiên và file ngầm định. Ba notebook là giao diện chính. VieNeuTTS Windows là công cụ sản xuất audio dự phòng độc lập với chúng; gói EXE được quan sát qua giao diện, thông tin SDK và runtime.
- **Định vị** `NBxx cN:Lx–y` là notebook tương ứng, cell thứ N tính cả Markdown, dòng tính từ đầu cell. `studio_core/…` và `config/…` nằm dưới `colab_factory`. **Tái hiện** là đã chạy và quan sát. **Đối chiếu mã** là hành vi suy ra trực tiếp từ nhánh triển khai, chưa chạy ca đó. **Chờ đo** là giả thuyết hoặc tiêu chí chưa có kết quả đo phù hợp.
- **Mức độ** P0 ưu tiên xử lý ngay vì mất tính toàn vẹn hoặc xuất nhầm nội dung. P1 chặn nghiệm thu workflow hoặc chất lượng xuất bản. P2 ảnh hưởng vận hành, khả năng bảo trì hoặc mở rộng. P3 cải thiện trải nghiệm. Mức độ áp dụng cho sản phẩm trong phạm vi kiểm toán.

## Phát hiện đã tái hiện hoặc đối chiếu được với mã

### A01 · Sửa bản dịch hoặc kịch bản nhưng MP4 có thể giữ giọng cũ

1. **Vấn đề** Cache được đánh dấu hợp lệ theo tên bước và sự tồn tại của output.
2. **Bằng chứng** **Tái hiện.** `NB01_stale_translation` giữ câu Việt cũ sau khi thay `translated_vi.srt`. `NB02_stale_voice` so sánh WAV trước và sau khi thay kịch bản. `checkpoint.py:39–51`, NB01 c4:L27–33 và c5:L15–36, NB02 c6:L13–24, NB03 c5:L11–54, `image_gen.py:63–66`.
3. **Nguyên nhân gốc** Cache thiếu fingerprint nguồn, cấu hình, giọng/model, phiên bản pipeline và quan hệ đầu vào–đầu ra. Cache đoạn/chương dựa vào chỉ số hoặc tên file.
4. **Mức độ** P0.
5. **Ảnh hưởng** Người vận hành có thể xuất bản lời kể, sub, ảnh hoặc timeline đã lỗi thời; NB01 còn có thể giữ transcript cũ sau khi đổi video nguồn. Cờ ép chạy lại hiệu lực theo từng bước, dễ bỏ sót phụ thuộc.
6. **Giải pháp** Lưu manifest theo bước, gồm fingerprint nguồn và cấu hình, phiên bản công cụ, thông tin artifact và danh sách bước phụ thuộc. Tính lại các nút bị ảnh hưởng theo đồ thị.
7. **Nghiệm thu** Thay lần lượt video nguồn, SRT, một câu kịch bản, giọng, speed, prompt ảnh, nhạc. Chỉ phần phụ thuộc tính lại, đầu ra phản ánh bản mới, log nêu rõ cache hit/miss. Chạy hai lần cùng input, lần hai dùng lại các artifact hợp lệ.

### A02 · Checkpoint nhận media hỏng và ghi đè trạng thái từ phiên khác

1. **Vấn đề** File khác rỗng được coi là hợp lệ. Hai bản checkpoint đọc trước khi một bản ghi có thể làm mất cập nhật của nhau.
2. **Bằng chứng** **Tái hiện.** `parser_checkpoint_edge_cases` ghi 16 byte vào `voice.wav`, `is_done` trả `true` còn `ffprobe` trả lỗi. Ghi `writer_a` rồi `writer_b` từ hai instance đã đọc, kết quả chỉ giữ `writer_b`. JSON hợp lệ với `steps` là list gây `AttributeError`. `checkpoint.py:21–51,53–75`.
3. **Nguyên nhân gốc** `os.replace` giúp thay file JSON nhưng thao tác read–modify–write thiếu khóa, schema và kiểm tra artifact. Hai writer dùng chung tên file tạm.
4. **Mức độ** P0.
5. **Ảnh hưởng** Resume báo xong với output không dùng được, hoặc quên bước đã hoàn thành; job dài phải làm lại và khó truy nguyên.
6. **Giải pháp** Validation schema có version, lock theo job và file tạm riêng mỗi writer. Xác thực media bằng probe/decode theo loại, commit artifact đã xác thực trước khi cập nhật manifest.
7. **Nghiệm thu** Fault injection với WAV/JSON lỗi, process kill ngay trước/sau commit và hai kernel cùng job. Snapshot mới nhất hợp lệ hoặc job báo có writer đang chạy. Checkpoint cũ được migrate hoặc yêu cầu rebuild có thông báo.

### A03 · Dub Remake có thể trôi khỏi hình và chạy thêm sau khi hết frame

1. **Vấn đề** Đoạn lồng dài đẩy các đoạn sau trễ. Render có thể trả thành công với thời lượng hai stream khác nhau đáng kể.
2. **Bằng chứng** **Tái hiện phần mux.** `remake_drift` dùng nguồn 6,000 s và audio 16,000 s; `ffprobe` thấy video 14,000 s và audio 16,000 s. **Đối chiếu mã phần xếp lời.** NB01 c5:L40–75 dùng `max` với cursor, giới hạn tối thiểu 0,45 s và không kiểm tra drift; `tts_vieneu.py:227–250` chặn hệ số tăng tốc; `video_renderer.py:246–247,291–305` chỉ clone đuôi 8 s.
3. **Nguyên nhân gốc** Ba mốc thời gian nguồn, giọng và phụ đề thiếu một hợp đồng chung về giới hạn retiming, overflow và duration stream cuối.
4. **Mức độ** P1.
5. **Ảnh hưởng** Lời/sub có thể trễ so với hình hoặc người xem chỉ còn nghe trong khi hình dừng; MP4 decode được vẫn có thể sai nhịp dựng.
6. **Giải pháp** Giữ timeline nguồn làm chuẩn, đo drift theo cue, trả lại cue cần rút lời. Quy định riêng trường hợp chủ động kéo hình, xác thực cả hai stream sau mux.
7. **Nghiệm thu** Ca ngắn, cue dày và lời vượt slot 50% phải tuân ngân sách drift đã chốt hoặc dừng với danh sách cue. Với 24 fps, lệch duration A/V cuối ≤ 1 frame cộng một AAC packet. Kiểm tra ba mốc đối chiếu hình–lời–sub ở đầu, giữa và cuối.

### A04 · Vùng làm mờ Remake lệch khỏi chữ nguồn sau khi đổi sang 9:16

1. **Vấn đề** Tùy chọn mặc định `blur_bottom` làm mờ đáy canvas thay vì đáy hình nguồn hiển thị.
2. **Bằng chứng** **Tái hiện và xem khung hình.** `remake_9x16_1s.png` hiển thị rõ `CHỮ GỐC TRÊN HÌNH NGANG` ở dưới khung nguồn và dòng Việt riêng gần đáy canvas. Ở mẫu `remake_16x9_1s.png`, vùng mờ che phần lớn chữ nhưng một số nét trên còn lộ. `video_renderer.py:249–271`, NB01 c3:L14–16.
3. **Nguyên nhân gốc** Tỉ lệ mask quy chiếu canvas sau contain/cover. Foreground 16:9 căn giữa trong 9:16, còn strip bắt đầu ở khoảng `0,84 × 1920`.
4. **Mức độ** P1.
5. **Ảnh hưởng** Hai lớp chữ cạnh tranh, giảm tính dễ đọc và có thể che phần hình sai vị trí.
6. **Giải pháp** Chọn ROI trên hệ tọa độ nguồn trước resize/crop và áp mask lên các nhánh hiển thị liên quan. Thêm khung preview ROI và kiểm tra đầu/giữa/cuối.
7. **Nghiệm thu** Bộ hình có chữ ở ba cao độ và ba tỉ lệ nguồn xuất thử 9:16/16:9. Trên chế độ che chữ, chữ nguồn không đọc lại được trong ROI đã chọn, sub Việt nằm trong vùng an toàn và chi tiết ngoài ROI vẫn nguyên vẹn theo ảnh đối chiếu.

### A05 · Bộ nhập bản dịch chấp nhận timeline sai hoặc trùng

1. **Vấn đề** Có thể nhập đồng thời bản đầy đủ và các phần đã ghép, giữ cue chồng hoặc cue kết thúc trước điểm bắt đầu.
2. **Bằng chứng** **Tái hiện.** `parser_checkpoint_edge_cases` nạp hai cue trùng `[0,1]` từ `translated_vi.srt` và part 01; `parse_srt` giữ cue `[3,1]`. `gpt_bridge.py:235–254`, `script_parser.py:271–317`, NB01 c5:L26–32.
3. **Nguyên nhân gốc** Glob rộng, sort tên file, đánh lại ID và thiếu schema đối chiếu cue gốc, duration, số phần và thứ tự.
4. **Mức độ** P1.
5. **Ảnh hưởng** Đọc lặp, sai thứ tự, lồng thiếu hoặc tốn TTS cho input lỗi. Người vận hành khó thấy part nào cần sửa trước khi chạy.
6. **Giải pháp** Chọn rõ chế độ file đầy đủ hoặc danh sách part trong manifest. Đối chiếu ID/timestamp gốc và báo lỗi theo tên file, số cue. Áp validation chung cho cả SRT và JSON.
7. **Nghiệm thu** Từ chối part thiếu/trùng, JSON sai kiểu, timestamp NaN/âm/ngược/vượt nguồn. Nhập được SRT UTF-8 BOM/CRLF và phần đánh số hai chữ số. Đếm cue khớp source trước khi cấp tài nguyên TTS.

### A06 · LUFS được đặt cho stem giọng nhưng notebook gán mục tiêu cho thành phẩm

1. **Vấn đề** Mức loudness voice chưa bảo đảm loudness và true peak của file AAC cuối.
2. **Bằng chứng** **Đối chiếu mã và đo.** `audio_mixer.py:48–68,160–172,196–215,238–258` chạy `loudnorm` trước mix, limiter không tắt `level` tự động, thiếu bước đo lại đầu ra. Trong bộ giọng thật, NB01 −14,56, NB02 −14,81, NB03 −15,61 LUFS-I. Mute, SFX và ducking có hiệu ứng như dự kiến trên tone fixture. NB03 c1:L4–6 quảng bá −16 LUFS cho âm thanh nghe đêm. [Số đo chi tiết](QUALITY_BASELINE.md)
3. **Nguyên nhân gốc** Preset mô tả stem và giao phẩm bằng cùng một mục tiêu; limiter sample peak và encode AAC có thể thay đổi headroom. Gain nhạc là gain tương đối với nguồn thay đổi được.
4. **Mức độ** P1.
5. **Ảnh hưởng** Âm lượng thành phẩm giữa nguồn có thể không đồng nhất; SFX, ducking và lời cần được nghe kiểm lại, nhất là loa điện thoại.
6. **Giải pháp** Tách thông số stem và master, chuẩn hóa mức asset/preset, đo cuối sau AAC. Dùng xử lý hai pass khi cần và lưu LUFS-I/LRA/dBTP kèm báo cáo QA.
7. **Nghiệm thu** Trên ba bài thoại đại diện theo luồng, MP4 có loudness trong ±1 LU quanh mục tiêu đã phê duyệt, true peak ≤ −1 dBTP và đạt bài nghe loa điện thoại/tai nghe. SFX đúng mốc và âm nền giảm đủ trong đoạn thoại hoặc cửa sổ ngắt nhạc.

### A07 · Thẻ đạo diễn không nhất quán và mốc cảnh có thể lệch trong clip ngắn

1. **Vấn đề** Thẻ inline dùng giới hạn khác thẻ đứng riêng. Mốc chuyển ảnh có thể ngừng bám mốc thoại khi scene ngắn.
2. **Bằng chứng** **Tái hiện parser.** `[NGHỈ 99s]` đứng riêng ra 6 s, inline ra 99 s; `[SFX: tên sai]` thành `speech`. **Đối chiếu mã timeline.** NB02 c6:L72–106,L112–117 ép cảnh ≥1 s; `video_renderer.py:98–116,140–153` làm thêm floor, làm tròn frame, fade vào/ra 0,9 s mỗi clip rồi mux `-shortest`. Nhánh cảnh ngắn và quá nhiều cảnh cần ca timeline riêng.
3. **Nguyên nhân gốc** Parser có hai nhánh xác thực riêng. Dựng hình dựa vào thời lượng từng clip thay vì mốc scene tuyệt đối đã lượng tử hóa một lần.
4. **Mức độ** P1.
5. **Ảnh hưởng** Khoảng im dài hoặc đọc thẻ thành lời; cảnh có thể tối liên tục vì hai fade sát nhau hoặc lệch điểm tiếng động.
6. **Giải pháp** Chuẩn hóa DSL, lint kịch bản, có dòng lỗi rõ. Xây một timeline sample/frame chung, chính sách cảnh quá ngắn, kiểu transition và cách giữ đuôi.
7. **Nghiệm thu** Thẻ tương đương cho kết quả giống nhau, thẻ không hợp lệ có cảnh báo. Fixture cảnh 0,25 s/1 s, cảnh A–B–A, cảnh rỗng, SFX/cue tại biên cho mốc scene trong ±1 frame và audio trong ±20 ms. Kiểm tra fade ở tốc độ phát thường.

### A08 · Horror có thể xuất master với mọi cảnh cùng một ảnh fallback

1. **Vấn đề** Khi không dùng SDXL và không có ảnh tự cung cấp, mọi cảnh nhận nền tối giống nhau.
2. **Bằng chứng** **Tái hiện.** `NB02_fallback_image_hashes` trả cùng SHA-256 cho hai cảnh trong demo. NB02 c7:L13–39 gọi `create_fallback_dark_bg(img_p)` với cùng tham số; `image_gen.py:93–107` dựng gradient cố định.
3. **Nguyên nhân gốc** Chưa phân biệt asset nháp với asset duyệt xuất bản trong manifest. Chế độ `final` không xác nhận điều kiện ảnh đầu vào.
4. **Mức độ** P1 cho master xuất bản, P3 với chế độ thử nhanh.
5. **Ảnh hưởng** Clip đúng kỹ thuật nhưng thiếu hình minh họa POV theo phân cảnh, giảm khả năng kiểm tra continuity và hình ảnh hứa hẹn ở thumbnail.
6. **Giải pháp** Gắn nhãn preview rõ, hiển thị storyboard trước mix/render, giới hạn master bằng xác nhận có ảnh hợp lệ cho từng scene hoặc xác nhận dùng lặp có chủ ý.
7. **Nghiệm thu** Chạy CPU khi không có ảnh cho ra preview và báo trạng thái rõ. Chế độ master có danh sách cảnh thiếu ảnh và chỉ tiếp tục sau khi xử lý. Kiểm tra hai file khác nhau nhưng hình trùng bằng hash/nội dung.

### A09 · Audiobook âm thầm bỏ nội dung khi làm sạch và đọc định dạng sách

1. **Vấn đề** Dòng chứa URL bị xóa toàn bộ, kể cả khi là lời văn. Trình đọc PDF và EPUB có giới hạn về OCR và thứ tự chương.
2. **Bằng chứng** **Tái hiện.** Dòng `Tôi nhìn địa chỉ https://example.test rồi đi.` biến mất còn câu tiếp theo giữ lại. EPUB có spine `Chương 1 → Chương 2` cho thứ tự ngược; PDF ảnh cho 0 chương, TXT/DOCX/PDF text đọc được chương thử. **Đối chiếu mã.** Nếu chương đơn có một đoạn khổng lồ, fallback vẫn giữ nguyên đoạn đó. `script_parser.py:116–155,159–171,184–227` · [Kết quả định dạng](audit_evidence/extra/extra_results.json)
3. **Nguyên nhân gốc** Cleanup theo regex mức dòng, thiếu biên bản dòng bị loại và contract theo loại tài liệu. Tách chương chỉ cắt tại biên đoạn.
4. **Mức độ** P1.
5. **Ảnh hưởng** Thiếu lời, thứ tự sai hoặc đầu vào rỗng; bản audio có thể không còn đại diện tài liệu gốc.
6. **Giải pháp** Áp cleanup có thể preview/undo, giữ mapping nguồn. Đọc spine EPUB, hiển thị PDF scan cần OCR hoặc dùng OCR có kiểm duyệt. Bảo toàn heading và giới hạn chunk theo kích thước.
7. **Nghiệm thu** Gold corpus TXT/MD/DOCX/EPUB/PDF với TOC, PDF scan, dòng có URL và chương một đoạn. Bảo toàn trật tự và văn bản dự kiến, báo số trang/dòng bị bỏ, từ chối zero-content trước TTS.

### A10 · Hợp đồng wrapper TTS không kiểm tra chunk, batch và thông số WAV

1. **Vấn đề** Chunk có thể vượt giới hạn công bố. Wrapper chấp nhận batch thiếu kết quả và ghi WAV theo sample rate cố định.
2. **Bằng chứng** **Tái hiện chunk.** Chuỗi không dấu câu cho đoạn 559 ký tự dù `max_chars=220`. **Đối chiếu mã.** `tts_vieneu.py:36–69,121–163` dùng `zip(batch, audios)` và ghi 48 kHz, thiếu kiểm tra số lượng, kích thước, dtype, giá trị hữu hạn, rate SDK hoặc file lỗi sau ghi. Không giả định SDK 3.8.6 thực sự trả thiếu.
3. **Nguyên nhân gốc** Wrapper dựa vào mặc định backend và khả năng chia nội bộ của SDK, còn notebook coi đường dẫn trả về là output hợp lệ.
4. **Mức độ** P1.
5. **Ảnh hưởng** Đoạn có thể rỗng, mất ở bước mix, nghe sai tốc độ khi đổi backend, hoặc chỉ báo lỗi ở bước xa nơi phát sinh.
6. **Giải pháp** Pin SDK/model, chuẩn hóa chunk Unicode có hard split, kiểm tra cardinality, độ dài, sample rate và dữ liệu trước publish. Ánh xạ giọng rõ và ghi lỗi theo ID đoạn.
7. **Nghiệm thu** Test đoạn 0/219/220/221 ký tự, câu dài không dấu cách phù hợp, voice name sai, mock thiếu một WAV, dạng stereo/rate khác và NaN. Xuất file hợp lệ đúng số đoạn hoặc lỗi có ID đoạn; test riêng nhánh batch CUDA.

### A11 · Hậu kỳ và workspace khó mở rộng đến job dài

1. **Vấn đề** Chi phí của NB01/NB02/NB03 tăng theo media vài lớp và số subprocess nhỏ; hiện không có đo lường per-stage trong notebook.
2. **Bằng chứng** **Đối chiếu mã và tính toán.** NB01 c5:L61–72 giữ canvas `float32` và bản `np.clip` cùng lúc, khoảng 1,382 GB cho hai mảng mono ở 60 phút theo đơn vị thập phân. NB02 c6:L84–106 và NB03 c5:L84–118 probe/FX từng chunk và ghi file khoảng nghỉ. `video_renderer.py:105–136,369–385` upscale/tạo hiệu ứng CPU dù chọn encoder NVENC. WAV 48 kHz stereo PCM16 khoảng 691 MB/giờ mỗi bản.
3. **Nguyên nhân gốc** Dựng trực tiếp nhiều artifact trong workspace, thiếu streaming hoặc ghi theo block, thiếu profiling và vòng đời scratch.
4. **Mức độ** P2, nâng lên P1 nếu benchmark job đại diện vượt ngân sách hoặc OOM.
5. **Ảnh hưởng** Thời gian cold/warm khó đoán, có thể chạm giới hạn RAM/dung lượng/Drive I/O, tăng khả năng phiên cloud kết thúc giữa render.
6. **Giải pháp** Đo từng stage, chuyển canvas dài sang streaming/file-backed, dùng scratch local và commit theo chặng, tái dùng metadata/FFT input, tối ưu filter đã đo là nút thắt.
7. **Nghiệm thu** Chạy benchmark [QUALITY_BASELINE.md](QUALITY_BASELINE.md) theo lớp thời lượng, thống kê cold/warm, RTF, peak RSS/VRAM và scratch. Output đã tối ưu phải đạt các phép đối chiếu timeline và loudness trước khi nhận số tăng tốc.

### A12 · Hậu kỳ thiếu commit theo job và preflight cho compilation

1. **Vấn đề** Render ghi trực tiếp MP4 và dùng tên file tạm cố định. Compilation bỏ qua clip thiếu và dùng stream copy cho các clip được chọn.
2. **Bằng chứng** **Tái hiện.** Khi dừng FFmpeg giữa lần ghi A_wave, bản sao MP4 hợp lệ 5.545.194 byte ở đường dẫn đích trở thành 0 byte và không probe được. `NB02_compilation_compatible` nhận hai clip hợp lệ và một clip không có, xuất danh sách hai chapter. `video_renderer.py:92–104,140–153,164–190,371–389`; `audio_mixer.py:91,188,230`; NB02 c9:L9–21. Nhánh khác codec/fps/resolution cần kiểm thử riêng. [Log fault injection](audit_evidence/extra/extra_results.json)
3. **Nguyên nhân gốc** Temp không scoped theo attempt, chưa kiểm tra đặc trưng stream/PTS/track trước concat, tạo chapters trước khi biết mux hoàn tất.
4. **Mức độ** P0 khi ghi đè master; P1 đối với tính đầy đủ của compilation.
5. **Ảnh hưởng** Job đang chạy có thể ghi đè bản đã duyệt; dừng giữa chừng để lại file đích hoặc chapters lẻ. Compilation có thể thiếu tập mà người vận hành chỉ thấy sau khi xem.
6. **Giải pháp** Stage theo attempt, validate rồi commit cặp MP4/chapters. Lập kế hoạch normalize clip lệch format hoặc báo chi tiết và đưa ra lựa chọn ghép thiếu có xác nhận.
7. **Nghiệm thu** Clip thiếu, hỏng, lệch codec/fps/rate, đường dẫn có dấu/khoảng trắng/dấu nháy, và kill giữa mux. MP4 đã duyệt vẫn nguyên hash. Compilation thành công có đúng số tập, đúng thứ tự, mọi chapter trùng mốc bắt đầu trong ±1 s.

### A13 · Setup và preset phát sinh nhiều nguồn cấu hình lệch nhau

1. **Vấn đề** Notebook cài phần lớn gói không pin và dùng giá trị trực tiếp. `presets.yaml` trông như nguồn dùng chung nhưng không được các notebook nạp.
2. **Bằng chứng** **Đối chiếu mã.** `config/presets.yaml`, `colab_env.py:156–160`, NB01/NB02/NB03 c2–3. Ví dụ preset Audiobook chapter pause 2 s còn NB03 c5:L28–30,L113–114 dùng 1,80 s; ducking preset Remake đặt 6 còn `audio_mixer.py:203` đặt 5. Các cell setup tra `/content/drive` trước khi core nhận diện Kaggle.
3. **Nguyên nhân gốc** Chưa có schema/config ưu tiên rõ, runtime setup và hướng dẫn được viết riêng ở từng notebook.
4. **Mức độ** P2.
5. **Ảnh hưởng** Sửa YAML có thể không đổi output. Fresh runtime và chuyển qua Kaggle có thể cần điều chỉnh thủ công. Khó tái lập benchmark hoặc lỗi theo phiên bản.
6. **Giải pháp** Một preflight theo môi trường, một schema và lock phần phụ thuộc theo nhóm chức năng, log cấu hình hiệu lực gồm giá trị override model/FFmpeg và CUDA/cuDNN.
7. **Nghiệm thu** Hai phiên sạch trên môi trường công bố cài và chạy smoke với cùng phiên bản. Đổi test preset phải thay đổi thông số thực tế, override qua UI có log. Runtime thiếu gói/GPU báo sớm đúng bước.

### A14 · Giao diện notebook chưa xác nhận đầu vào, mục đích chạy và giao phẩm trước khi render

1. **Vấn đề** Luồng mới, resume và demo dùng chung form/outputs; không có trang preflight tổng hợp.
2. **Bằng chứng** **Tái hiện.** NB02 mặc định sinh `sample_final_script.md`, cell tiếp lại cần `final_script.md`; test fresh dừng đến khi bật `USE_SAMPLE_DEMO`. Prompt pack mặc định xuất 5 file khi thiếu outlier dù heading nói 6. **Đối chiếu mã.** NB01 c4:L18–25 và NB03 c4:L8–27 chọn file đầu tiên khi thiếu đúng tên; NB03 mặc định có thể tự tạo sách demo. NB01 c6 và NB02 c8 chủ yếu in đường dẫn; NB02/NB03 có preview thumbnail.
3. **Nguyên nhân gốc** UI tổ chức theo thứ tự script và biến notebook; chưa có trạng thái theo người dùng, kiểm tra đầu vào thực tế và phân biệt preview/master.
4. **Mức độ** P2.
5. **Ảnh hưởng** Dễ chạy nhầm nguồn, dùng demo nhầm như bản chính hoặc làm mất thời gian tìm file/thread đang chờ. Độ dễ thao tác nút Colab thực tế vẫn cần phiên dùng thử.
6. **Giải pháp** Cung cấp chọn nguồn tường minh, trạng thái `chờ đầu vào`/`preview`/`đủ điều kiện xuất`, bảng đường dẫn, preview audio/video 10–30 giây và lỗi theo stage. Giao diện chính và app WAV dự phòng cần tài liệu phân biệt.
7. **Nghiệm thu** Hai người mới hoàn thành mỗi demo có hướng dẫn trong 2 lần thử, giải thích được file nào cần đưa vào, file nào sẽ xuất, đang ở stage nào và cách resume. Ca 0/1/2 file nguồn hiển thị đúng lựa chọn, có trạng thái khi chờ hoặc lỗi.

### A15 · Tiêu đề và phụ đề thiếu kiểm tra hình học và ký tự khi xuất

1. **Vấn đề** Tiêu đề thumbnail tự cắt dòng và video title chỉ cắt theo số ký tự. Renderer tùy chọn burn có thể dùng ASS cũ khi không có cue mới.
2. **Bằng chứng** **Tái hiện nhãn bị cắt.** Thumbnail demo NB03 hiển thị `TẬP 1 · TRUYỆN AUDIO NGHE`, mất `ĐÊM`; NB03 c6:L33–39 cắt `EPISODE_LABEL[:26]`. **Đối chiếu mã.** `image_gen.py:152–185` cắt chỉ còn hai dòng trước khi đo pixel; `video_renderer.py:58–65,226–232,273–283,333–346` kiểm tra sự có mặt của `.ass` rồi dùng lại và thoát chuỗi drawtext theo một số ký tự cố định. Khung 9:16 dùng mẫu tiếng Việt ngắn đã đọc được ở kích thước gốc.
3. **Nguyên nhân gốc** Chưa có hợp đồng typography, escaping định dạng, textfile cùng lifecycle với job và bước preflight đo vùng chữ.
4. **Mức độ** P2.
5. **Ảnh hưởng** Mất từ cuối tiêu đề, chữ ra ngoài biên, render có thể báo lỗi với văn bản/path hợp lệ, hoặc hiện phụ đề của lần trước.
6. **Giải pháp** Đo pixel trước render và phản hồi khi tiêu đề quá dài, dùng tệp text riêng để truyền chữ cho filter, tạo ASS theo attempt và yêu cầu dữ liệu hợp lệ khi bật burn.
7. **Nghiệm thu** Test dòng Việt dài, Unicode tổ hợp, `%`, dấu nháy, dấu hai chấm, hai cue liền nhau và render lại sau khi xóa cue. Text QA đạt kiểm tra 320 px và safe area dọc/ngang; ASS/SRT thuộc cùng attempt.

### A16 · Tuyên bố về quyền sử dụng và trạng thái duyệt vượt quá dữ liệu mà tool có

1. **Vấn đề** README khẳng định starter không bao giờ bị Content ID, NB01 gắn “Sạch Bản Quyền”, còn `final_script.md` được dùng như tín hiệu đã duyệt.
2. **Bằng chứng** **Đối chiếu mã và tài liệu.** `README_SETUP.md:25–35`, NB01 c1:L1–9, NB02 c5:L7–23, `studio/03_brand_kit_rights.md` và playbook yêu cầu kiểm tra nguồn/biên tập. Renderer NB01 vẫn tái sử dụng hình nguồn (`video_renderer.py:291–303`). File nhập không kèm metadata duyệt hoặc quyền sử dụng.
3. **Nguyên nhân gốc** Trạng thái xử lý kỹ thuật và quyết định biên tập/quyền sử dụng đang được trình bày như một trạng thái duy nhất.
4. **Mức độ** P1 đối với gate xuất bản.
5. **Ảnh hưởng** Người duyệt thiếu audit trail về asset, nơi lưu giấy phép hoặc phiên bản script đã được phê duyệt. Kết quả thực tế của nền tảng chưa được thử trong cuộc kiểm toán này.
6. **Giải pháp** Lưu manifest quyền sử dụng cho video/ảnh/nhạc/giọng, lịch sử duyệt script theo hash và trạng thái QA. Chỉnh thông điệp UI/README theo bằng chứng hệ thống sở hữu.
7. **Nghiệm thu** Mỗi gói giao xuất bản có manifest nguồn, người duyệt, bản script và video cuối liên kết được. Thiếu bằng chứng duyệt thì trạng thái master chờ kiểm tra; preview vẫn chạy.

### A17 · Lỗi hạ tầng thiếu thông tin phục hồi và hệ thống thiếu bộ regression có thể chạy lại

1. **Vấn đề** Đường lỗi FFmpeg không trả metrics/progress/timeout; chưa thấy bộ test hoặc cấu hình CI của sản phẩm trong các thư mục kiểm toán.
2. **Bằng chứng** **Đối chiếu mã.** `colab_env.py:108–153` probe NVENC bằng clip nhỏ rồi chọn encoder; `run_ffmpeg` giữ stderr và chỉ xử lý cuối, không timeout; `probe_duration` quy lỗi hoặc duration thiếu về `0.0`. `rg --files` trong `colab_factory` và `studio` chỉ thấy notebook, module, tài liệu và asset. Gói test của cuộc kiểm toán nằm riêng ở `audit_evidence`.
3. **Nguyên nhân gốc** Tích hợp FFmpeg và notebook theo lần gọi độc lập; chưa có API lỗi có kiểu, capability preflight hoặc CI kiểm tra output.
4. **Mức độ** P2. Nếu lỗi NVENC sau probe làm mất một lần dựng dài, tác động có thể lên P1.
5. **Ảnh hưởng** Dừng hoặc treo khó chẩn đoán, log khó phát hiện stage chậm. Render thật có thể thất bại vì driver, kích thước, thời điểm cạnh tranh tài nguyên hoặc filter thiếu dù capability probe trước đó thành công.
6. **Giải pháp** Preflight executable/filters/encoder và benchmark theo preset. Thêm progress, timeout/cancel, mã lỗi và nhánh retry CPU cho lỗi encoder đã phân loại. Dùng fixture ở CI và chốt gate cho output qua decode/probe/QC.
7. **Nghiệm thu** CI bắt được regression cho A01–A10. Mô phỏng thiếu ffprobe, kill, GPU encoder lỗi giữa việc, clip hỏng, disk full và subprocess treo. Workflow luôn trả trạng thái actionable, không publish file dở hoặc ghi log dữ liệu nhạy cảm.

### A18 · Template Audiobook 1 fps có duration video ngắn hơn audio

1. **Vấn đề** `A_still` ghi số frame nguyên trong khi audio có thời lượng lẻ; hai track có thể kết thúc ở thời điểm khác nhau.
2. **Bằng chứng** **Tái hiện.** Trong mẫu giọng thật, `A_wave` có video/audio 77,000/76,983 s, `A_still` có 76,000/76,983 s; cả hai decode được. Tone fixture có kết quả tương tự, lệch 0,784 s. `video_renderer.py:356–367` dùng `-framerate 1`, `-r 1`, `-t` và `-shortest`.
3. **Nguyên nhân gốc** Thời lượng track ảnh bị lượng tử hóa theo giây; chưa đặt duration frame cuối theo audio hoặc kiểm tra packet cuối ở hậu kỳ.
4. **Mức độ** P2.
5. **Ảnh hưởng** Container báo thời lượng dựa trên audio nhưng video track kết thúc sớm; các bước thêm intro/outro, concat hoặc transcode có thể xử lý phần đuôi khác nhau. Hành vi giữ frame cuối giữa các player chưa đo.
6. **Giải pháp** Định nghĩa rõ độ dài track đầu ra, chọn timebase/duration frame cuối phù hợp hoặc pad có chủ đích, hậu kiểm theo packet.
7. **Nghiệm thu** Ca audio 0,2/1,05/58,784 s và 1 giờ có cả hai stream. Tại đoạn cuối hệ phát mục tiêu giữ hình theo đặc tả, duration lệch trong ngưỡng giao phẩm đã chốt và không làm giảm mục tiêu tốc độ `A_still`.

## Chưa xác minh đầy đủ trên môi trường mục tiêu

| Hạng mục | Bằng chứng hiện có và nguyên nhân cần kiểm tra | Mức độ nếu thất bại | Ảnh hưởng | Cách kiểm tra và tiêu chí |
|---|---|---|---|---|
| Colab T4/Kaggle, driver và NVENC | Máy audit chạy CPU; NB02/NB03 nạp model khác khi `HW["cuda"]`. Chưa có số GPU/VRAM trên T4 | P1 | Cài đặt, resume và thời gian render trên môi trường mục tiêu | Benchmark sạch và warm trên T4 với đúng phiên bản; thu `nvidia-smi` compute/encoder/VRAM và test thư mục Drive mount, fallback, quota reset. |
| ASR Hoa ngữ, Demucs, tải URL và ChatGPT Web | Chạy c5–6 NB01 từ SRT kiểm thử; chép lời, truy cập URL, hiệu quả tách stem và kết quả prompt chưa đo | P1 | Sai transcript, sai dịch hoặc nối cue gây sai ý và nhịp hình | Dùng video thử có quyền, có SRT chuẩn và cả nền nhiễu; đo CER, coverage, dịch và sai lệch cue theo baseline. |
| SDXL, consistency, ảnh bìa AI và clip dài | Có ảnh fallback và dữ liệu ngắn. `image_gen.py:39–44,68–78` nạp CUDA, `guidance_scale=0`; tác dụng negative prompt và khả năng khởi tạo chưa được chạy trên phiên GPU | P1 với phát hành ảnh AI | Lỗi setup, thiếu nhất quán hoặc hình mờ, chữ/faces ngoài ý muốn | Pin model/revision và diffusers, chạy 2 seed × 5 cảnh và A/B negative prompt; thẩm định hình, VRAM đỉnh và thời gian/image, kiểm thumbnail 320 px. |
| Voice clone, batch CUDA, chất lượng giọng phát hành | Đã xuất cả ba luồng với preset và ONNX INT8; wrapper CPU mặc định offline thiếu cache FP32. Clone, batch GPU và độ tự nhiên trên truyện dài chưa được chấm | P1 | Sai giọng, nuốt tiếng/sai dấu, chênh nhịp | Test xác nhận preset và mẫu clone được phép, nghe mù trên cả ba profile; đối chiếu đủ số chunk, so duration và WER/CER nội bộ. |
| QA dài hạn, UI Colab và xuất bản | Notebook local cho bằng chứng flow và file. Chưa chạy Colab qua trình duyệt, kiểm tra accessibility đầy đủ, audit loa/tai nghe thực địa hoặc đăng nền tảng | P1 cho quyết định xuất bản | Tốn công vận hành, sai loudness/hiển thị trên thiết bị, thiếu phục hồi sau nhiều giờ | Chạy bộ ca UI thực địa và job 10–12 phút, 45–60 phút, Audiobook 1–3 giờ; đi qua hai lần gián đoạn/resume, kiểm playback và thu kết quả theo baseline. |

## Các điểm nên giữ khi cải tiến

- Danh giới module parser, TTS, mixer, renderer và cầu nối editorial cho phép test từng phần. Giữ notebook làm UI mỏng sau khi chuyển thuật toán timeline, artifact manifest và orchestration vào lõi kiểm thử được.
- Các preset có phân biệt luồng, có font chữ Việt, thumbnail 320 px, sidecar CC ở NB02/NB03 và capability probe NVENC. Chuyển các đặc điểm này thành các cam kết đầu ra đo được.
- Việc kiểm toán giữ nguyên production. Tập đối chiếu SHA-256 có notebook, module, config, font và tài liệu đầu vào. Workspace không có `.git` để xác định revision, nên dùng danh sách hash làm nhận dạng snapshot. Runtime phụ thuộc và chứng cứ kiểm thử được cô lập dưới `audit_evidence`.
