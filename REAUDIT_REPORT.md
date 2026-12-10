# Independent Re-Audit & Release Gate Verification · S1A/S1B

**Ngày kiểm thử** 09/12/2026, giờ Việt Nam  
**Baseline** `67a1ad7` · **Implementation** `06c3770` · **HEAD được kiểm tra** `9098be5`

## Executive Summary

**Local Acceptance — FAIL.** Suite đạt **25/25** trên bản sửa. Cả **9/9 test mới** thất bại theo đúng hành vi hồi quy trên baseline. Tuy nhiên, bốn điều kiện chặn phát hành vẫn tái hiện được trên bản sửa. Writer đã bị thu hồi khóa vẫn thay được master, NB01 vẫn có thể xuất lời Việt từ nguồn cũ, cache WAV mất manifest vẫn được dùng để dựng lời, và MP4 dài có lỗi giải mã vẫn thay được master hợp lệ.

**Production Readiness — FAIL để phê duyệt.** Các lỗi local đã đủ để giữ cổng. Trạng thái thực nghiệm trên Colab, Drive FUSE, Kaggle, Linux và GPU là **NOT VERIFIED**. **Chưa chuyển sang giai đoạn S2 theo cổng nghiệm thu S1A/S1B.**

Luồng dựng bình thường đã xuất và giải mã hết 14 MP4. Khung hình giải mã khớp ở 7/7 cặp trước/sau, PCM khớp ở 5/7 cặp. Hai bản Remake có sai khác PCM nhỏ, cùng số mẫu và cùng chỉ số loudness. R08 đạt mục tiêu bỏ `ffprobe` cho WAV im lặng, còn các ca mở rộng phát hiện fast WAV validation chấp nhận file hỏng. Mọi kịch bản dùng dữ liệu kiểm thử riêng. Mã production giữ nguyên trong đợt này.

## 1 · Evidence Verification

- Chuỗi commit là `67a1ad7` → `06c3770` → `9098be5`. `06c3770` đổi 10 file với 1.606 dòng thêm, 185 dòng xóa. Phạm vi gồm ba notebook, năm module core, README cài đặt và file test mới. `9098be5` chỉ thêm 211 dòng `REMEDIATION_REPORT.md`. `git diff --check` sạch. Toàn bộ `colab_factory` ở HEAD khớp implementation commit. Trước khi re-audit, `REVIEW_REPORT.md` đã là file untracked. Git xác minh được mã và báo cáo remediation đã commit. [Báo cáo review](REVIEW_REPORT.md) · [Báo cáo remediation](REMEDIATION_REPORT.md)
- Đã đọc toàn bộ hai báo cáo, đối chiếu diff, các log RED/GREEN, benchmark bàn giao và fixture của bộ test. Agent 1 báo 25 test xanh trong 59,64 s. Lần chạy độc lập đạt 25 test trong **68,17 s**. Bản trước sửa được trích bằng `git archive` rồi chép nguyên file test mới vào vùng scratch. Cả chín test đỏ trong **17,58 s** và pytest báo exit 1. Các lỗi là assertion hoặc hành vi runtime mà mỗi test đặt ra. [GREEN của Agent 1](verification_evidence/p0_remediation/02_after_green_log.txt) · [RED của Agent 1](verification_evidence/p0_remediation/01_before_red_log.txt) · [GREEN độc lập](verification_evidence/independent_reaudit/suite_green.txt) · [RED độc lập](verification_evidence/independent_reaudit/suite_red.txt)
- Diff giữ nguyên 16 test cũ và fixture chung. Trong suite mới không thấy việc xóa assertion cũ, thêm skip hoặc xfail để đạt GREEN. R01 mở notebook thật và điều phối hai lần commit. R02 chạy lại ASR với transcript giả lập. R03 kiểm WAV cắt đuôi và sửa nội dung khi receipt còn nguyên. R04 kiểm `staged_output` mặc định. R05 kiểm fallback v1 và sửa headline. R06 đưa lỗi vào đúng schema lồng nhau. R07 thay/xóa nguồn chime. R08 kiểm subprocess count và cắt đuôi WAV chuẩn. Các fixture vẫn để hở quyền ghi artifact sau force unlock, mất transcript, mất receipt, packet lỗi ở MP4 dài và WAV ngoài mẫu PCM chuẩn. [Test mới](colab_factory/tests/test_p0_remediation.py)

## 2 · Verification Matrix và kiểm thử độc lập

| Hạng mục | Trạng thái local | Đã kiểm chứng |
|---|---|---|
| **R01 · Single writer, checkpoint và resume** | **FAIL** | Khóa cell khởi tạo và hai tiến trình Windows hoạt động. Commit đồng thời cho một thành công và một `ConcurrentCheckpointError`. Kill trước commit giữ hash checkpoint, tiến trình mới force unlock và resume được. Writer cũ vẫn thay MP4 sau khi bị thu hồi khóa. Lỗi ghi cũng để lại bước `done` trong bộ nhớ. |
| **R02 · Lineage Remake** | **FAIL** | C5/C6 chặn đúng khi transcript đổi và SRT giữ nguyên. Warm hit hoạt động khi video đổi nhưng transcript giữ nguyên. Xóa transcript vừa tạo hoặc sửa SRT chỉ về định dạng đều cho xuất lời Việt cũ. |
| **R03 · WAV cache có receipt** | **FAIL** | Cắt WAV và sửa nội dung khi manifest hợp lệ được phát hiện. Chạy lại ca cắt WAV tạo lại đúng một chunk và khôi phục byte/duration. Manifest sai kiểu `[]` cho phép dùng WAV bị đổi cùng size/mtime rồi ghi nhận digest mới. |
| **R04 · Staging MP4** | **FAIL** | Giữ được master trong 11/14 ca lỗi. Ba MP4 dài vẫn thay được master dù full decode thất bại. |
| **R05 · Fallback, provenance và thumbnail** | **FAIL** | Fallback v1 được nhận diện, sửa headline không gọi lại SDXL. Ảnh SDXL vừa ghi trước khi bị ngắt thiếu provenance và bị giữ lại sau khi đổi prompt. |
| **R06 · Phục hồi schema checkpoint** | **PASS** | Re-run `path: null` và `revision: -1` phục hồi checkpoint. Lỗi nguyên tử giữa trạng thái RAM và đĩa thuộc R01, ghi bên dưới. |
| **R07 · Xóa và thay chime nguồn** | **PASS** | Xóa/đổi `chuyen_chuong.wav` làm thay nội dung và mốc chương, xóa chime chuyển mốc chương 2 từ 5,36 s về 4,96 s. Tính toàn vẹn cache chime dẫn xuất **FAIL** ở ca mở rộng dưới R03. |
| **R08 · Tốc độ và tính đúng đắn WAV fast path** | **FAIL** | Microbenchmark **PASS** với 0 `ffprobe`. WAV PCM sai `fmt` và RF64 cắt đuôi vẫn được chấp nhận. WAV tốt có chunk `JUNK` rỗng bị từ chối. |

Đã chạy lại harness audit cũ trên cả hai revision ở chế độ adversarial, performance và replay. Trong log adversarial, `runner_error` chứa cả ngoại lệ chặn có chủ đích. Cụ thể `JobLockedError`, `StaleTranslationError` và `MediaValidationError` tại ba ca cũ là kết quả bảo vệ mong đợi. Ở baseline, đo race hai thread có lần trả lỗi replace của Windows. Kết luận về lỗi cạnh tranh dựa trên RED điều phối được và ca hai tiến trình thật, có kiểm tra checkpoint trên đĩa. [Adversarial trước sửa](verification_evidence/independent_reaudit/adv_before/results.json) · [Adversarial sau sửa](verification_evidence/independent_reaudit/adv_after/results.json) · [Kịch bản mở rộng](verification_evidence/independent_reaudit/expanded_checks.py) · [Kết quả mở rộng](verification_evidence/independent_reaudit/expanded/results.json) · [Kết quả lỗi ghi và cache chime](verification_evidence/independent_reaudit/expanded_extras_final/results.json)

## 3 · Các phát hiện mới, bước tái hiện và tiêu chí bản sửa

### RA01 · P0 · Writer mất khóa vẫn publish master · FAIL

- **Tái hiện.** `process_lock` chạy renderer Audiobook trong tiến trình A. Sau khi file staging đã qua validation, dừng A ngay trước `os.replace`. Tiến trình B force unlock, lấy khóa mới và ghi checkpoint cho master. Cho A tiếp tục.
- **Bằng chứng và ảnh hưởng.** Hash master đổi theo A. `mark_done` của A ném `JobLockedError`, khóa B còn nguyên, nhưng checkpoint của B trỏ vào master đã bị A thay. Tình huống xảy ra khi force unlock nhầm lúc worker cũ vẫn chạy hoặc bị treo rồi tiếp tục. Lệnh kill trước lúc commit và phục hồi khóa của tiến trình đã chết vẫn giữ checkpoint. [Kết quả `process_lock`](verification_evidence/independent_reaudit/expanded/results.json) · [Khóa và CAS](colab_factory/studio_core/checkpoint.py#L434) · [Publish staging](colab_factory/studio_core/colab_env.py#L566) · [Renderer Audiobook](colab_factory/studio_core/video_renderer.py#L373)
- **Nguyên nhân và bản sửa.** Quyền sở hữu được kiểm ở checkpoint, còn replace artifact diễn ra trước đó và ngoài giao thức khóa. Dùng cùng cơ chế tuần tự hóa cho việc chuyển khóa, kiểm token và publish. Giữ vùng khóa ngắn, thực hiện render và validation trước bước publish.
- **Nghiệm thu.** Lặp interleaving bằng hai tiến trình. Sau khi B nhận quyền, A không thay được master, artifact phụ do A ghi dở không được nhận khi resume, token và checkpoint của B vẫn hợp lệ. Force unlock sau khi A đã chết tiếp tục hoạt động. Lỗi replace mềm và hard kill giữ kết quả đã commit gần nhất.

### RA02 · P0 · Hai đường vòng qua kiểm tra nguồn và lời dịch · FAIL

- **Tái hiện.** `lineage` chạy NB01 c4/c5/c6 với bản nguồn nói `仓库` và SRT tiếng Việt về nhà kho. Đổi nguồn cùng độ dài rồi chạy ASR để nhận `机场`. C5 và C6 chặn ngay với SRT nguyên trạng. Đổi tên transcript mới để chuẩn bị resume, chạy c6. Khôi phục transcript, thêm một dòng trống vào SRT và chạy c5/c6.
- **Bằng chứng và ảnh hưởng.** Nhánh thiếu transcript tạo master mới bằng dub cũ. Nhánh sửa whitespace có danh sách cue giống hệt nhưng xuất lại “Bản dịch chỉ nói về nhà kho.” cho nguồn `机场`. Rủi ro là giao video sai nội dung với trạng thái hoàn thành. [Kết quả `lineage`](verification_evidence/independent_reaudit/expanded/results.json) · [Kiểm tra lineage](colab_factory/studio_core/gpt_bridge.py#L260) · [NB01 lưu dấu vết ASR và dub](colab_factory/notebooks/NB01_China_Video_Remake.ipynb#L200)
- **Nguyên nhân và bản sửa.** Thiếu file được coi là `NO_ASR` hoặc đi vòng qua kiểm tra khi đã có bằng chứng job chạy ASR. Dấu vết bản dịch dựa trên file fingerprint nên thay đổi định dạng được coi là cập nhật nội dung. Lưu digest cue chuẩn hóa và nguồn/transcript mà bản dịch đã được gắn vào. Khi checkpoint đã ghi ASR, thiếu hoặc lệch transcript phải chặn B2/B3 hoặc yêu cầu phục hồi đúng dữ liệu. Giữ đường dùng SRT thủ công và thao tác xác nhận rebind có chủ ý.
- **Nghiệm thu.** Kiểm actual publish B2/B3 với transcript bị mất, whitespace/BOM hoặc đánh số cue lại, cue thực sự đổi, nguồn cùng transcript và rebind có xác nhận. Hai nhánh lỗi giữ nguyên hash master và trạng thái checkpoint có thể resume. Với nguồn đổi nhưng transcript giữ nguyên, warm run giữ số lần gọi TTS bằng 0.

### RA03 · P0 · Cache WAV không có receipt hợp lệ được nhận lại · FAIL

- **Tái hiện.** `malformed_manifest` tạo dub qua NB01, thay chunk bằng PCM hợp lệ có cùng size và mtime, ghi `[]` vào manifest rồi xóa sidecar để buộc stage chạy lại. `interrupted_manifest_write` đưa `PermissionError` vào lần replace manifest đầu tiên, để lại WAV chưa có receipt. Sau khi thay WAV bằng file cùng kích thước, chạy lại c5. TTS giả lập xác định bằng call count. WAV và dub đầu ra là file thật.
- **Bằng chứng và ảnh hưởng.** Cả hai ca có 0 lần tái tổng hợp. Ca manifest `[]` ghép WAV sai vào dub. Ca lỗi replace dọn file tạm và giữ bước ở trạng thái chưa hoàn thành, nhưng khi retry lại ghi nhận digest của WAV thay thế. Cả hai kết thúc với checkpoint `done`. [Kết quả `malformed_manifest`](verification_evidence/independent_reaudit/expanded/results.json) · [Kết quả `interrupted_manifest_write`](verification_evidence/independent_reaudit/expanded_extras_final/results.json) · [Đọc và đối chiếu manifest](colab_factory/studio_core/tts_vieneu.py#L85)
- **Nguyên nhân và bản sửa.** Manifest thiếu/sai shape trở thành `{}`. Kiểm size/hash chỉ chạy khi có entry dạng dict cho đúng file. Yêu cầu receipt hợp lệ trước khi dùng lại chunk, đối chiếu digest và validation cấu trúc. Với cache legacy, xây lại entry chưa xác thực theo đường thông thường. Khi ghi bị ngắt giữa artifact và receipt, resume chỉ tin entry đã commit rồi dựng lại phần còn lại.
- **Nghiệm thu.** Chạy NB01 dub, NB02 timeline và NB03 book với receipt thiếu, JSON rỗng/sai kiểu, từng entry thiếu/sai và file WAV PCM thay cùng size/mtime. Tiêm lỗi trước replace manifest. Chỉ chunk mất chứng cứ được dựng lại, kết quả khớp cold run, cache tốt warm hit. Kết quả phải còn đúng sau khi khởi động tiến trình mới.

### RA04 · P0 · MP4 dài hỏng đầu hoặc giữa vẫn thay master · FAIL

- **Tái hiện.** `damaged_packets` tạo hai MP4 faststart H.264/AAC dài 12 s và 39 s. Với mỗi file, thay payload packet của từng stream ở đầu, giữa, cuối mà giữ nguyên độ dài container, rồi thêm một ca cắt đuôi file. Đưa từng candidate qua `staged_output` mặc định với một master tốt. Đối chứng bằng full decode `ffmpeg -v error -xerror -i <candidate> -map 0:v:0 -map 0:a:0 -f null -`.
- **Bằng chứng và ảnh hưởng.** Tất cả 12 ca sửa payload đều lỗi ở full decode. 12 s từ chối cả 7 ca. 39 s từ chối hai lỗi packet ở cuối, H.264 giữa file và ca cắt đuôi. Ba ca 39 s vẫn thay master tốt gồm AAC tại **0,597 s** và **19,499 s**, H.264 tại **0,583 s**. Vị trí và lỗi FFmpeg được ghi trong JSON. Agent 1 đã mô tả giới hạn nhánh dài ở §6. Lần chạy này xác nhận phạm vi thực tế bao gồm cả đầu file và AAC. [Kết quả `damaged_packets`](verification_evidence/independent_reaudit/expanded/results.json) · [Nhánh validation](colab_factory/studio_core/colab_env.py#L520) · [Giới hạn nêu trong bàn giao](REMEDIATION_REPORT.md#L186)
- **Nguyên nhân và bản sửa.** Demux stream copy và giải mã 5 s cuối không kiểm được packet chỉ lỗi khi vào decoder ở vùng trước đó. Full decode cả stream bắt buộc trước khi publish final master, mỗi nội dung staging chỉ cần xác thực một lần nếu checkpoint kiểm lại đúng định danh đã xác thực. Có thể dùng demux nhanh để phát hiện sớm lỗi container.
- **Nghiệm thu.** Cả 14 fixture lỗi phải giữ nguyên SHA-256 master và checkpoint. Fixture tốt qua cả hai nhánh thời lượng, có thêm mẫu ngay quanh 30 s. Ca kill/replace vẫn giữ master. Đo full decode một lần và phương án hiện tại trên cùng tập 45–180 phút. Xem thời gian đo được cùng số lỗi bỏ sót, với yêu cầu phát hiện lỗi stream trước publish giữ nguyên.

### RA05 · P1 · Ảnh mới sinh mất provenance sau khi kernel ngắt · FAIL

- **Tái hiện và bằng chứng.** `image_interruption` cho SDXL giả lập ghi `scene_01.png`, ngắt trước lúc ghi provenance, rồi đổi prompt và chạy lại NB02 c6. Chỉ `scene_02.png` được tạo. Scene 01 thiếu provenance, bước thumbnail vẫn `done`. Người dùng có thể nhận một cảnh từ prompt cũ. [Kết quả `image_interruption`](verification_evidence/independent_reaudit/expanded/results.json) · [Phân loại và sinh ảnh trong NB02](colab_factory/notebooks/NB02_Horror_Original_Studio.ipynb#L437)
- **Nguyên nhân, bản sửa và nghiệm thu.** Ảnh được ghi trước metadata, nên ảnh chưa có provenance có thể được hiểu là ảnh thủ công. Ghi nhận ảnh định sinh trước khi publish và phân biệt với ảnh thủ công. Ngắt trước/sau commit, sửa prompt/seed rồi resume, xác minh chỉ cảnh mất hoặc stale được sinh, ảnh thủ công giữ nguyên và sửa headline vẫn có 0 lần gọi SDXL. GPU thật còn **NOT VERIFIED**.

### RA06 · P1 · Lỗi replace để lại trạng thái `done` trong RAM · FAIL

- **Tái hiện và bằng chứng.** `checkpoint_failed_write` lưu một bước tốt, mô phỏng `PermissionError` tại `os.replace` của bước tiếp theo rồi bắt lỗi trong cùng kernel. SHA-256 checkpoint trên đĩa giữ nguyên, khi mở checkpoint bằng đối tượng mới không có bước lỗi, nhưng `is_done` ở đối tượng cũ trả `True`. Điều này có thể bỏ qua bước trên retry cùng kernel. [Kết quả `checkpoint_failed_write`](verification_evidence/independent_reaudit/expanded_extras_final/results.json) · [Cập nhật state trước khi save](colab_factory/studio_core/checkpoint.py#L551)
- **Nguyên nhân, bản sửa và nghiệm thu.** `mark_done` sửa trực tiếp `self.state` trước commit. Áp dụng state mới vào RAM sau commit thành công hoặc nạp lại state đã commit khi lưu thất bại. Tiêm lỗi `os.replace`, kiểm `mark_done` và `set_meta` cả trong cùng kernel và sau restart. Kết quả trong RAM phải khớp đĩa, lần retry ghi được đúng một revision.

### RA07 · P2 · Cache chime dẫn xuất chấp nhận audio thay thế · FAIL

- **Tái hiện và bằng chứng.** `chime_cache` dựng NB03 hai chương, thay vùng PCM của `_chime_<hash>.wav` bằng số byte bằng nhau, giữ header và chime nguồn. Xóa SRT đầu ra rồi chạy lại c5. WAV sách đổi và `book_tts` vẫn `done`. Hai ca R07 gốc xóa và thay chime nguồn đã đạt. [Kết quả `chime_cache`](verification_evidence/independent_reaudit/expanded_extras_final/results.json) · [Đường tái sử dụng chime](colab_factory/notebooks/NB03_Audiobook_Story_Factory.ipynb#L231)
- **Nguyên nhân, bản sửa và nghiệm thu.** Tên dẫn xuất nhận diện nguồn còn validation chỉ kiểm cấu trúc WAV. Dùng receipt như R03 hoặc dựng chime lại trong lần chạy stage khi thiếu receipt. Sau khi sửa PCM cùng size, audio và mốc chương phải trở về kết quả cold run. Các test xóa/đổi chime nguồn tiếp tục xanh.

### RA08 · P1 · Fast WAV validation sai ở `fmt`, chunk rỗng và RF64 · FAIL

- **Tái hiện và bằng chứng.** `wav_boundaries` dùng mono PCM16 48 kHz dài 0,8 s. Sửa `block_align` thành 4, fast path báo 0,4 s trong khi FFmpeg giải mã đủ 0,8 s. Sửa `bits_per_sample` thành 0, fast path báo hợp lệ nhưng full decode lỗi. Cắt 400 byte RF64, fast path vẫn chấp nhận 0,795833 s dù full decode lỗi. Chèn chunk `JUNK` hợp lệ dài 0 byte trước `fmt`, fast path từ chối trong khi FFmpeg giải mã hết 0,8 s. PCM RIFF cắt đuôi thường đã bị chặn. Thử lỗi replace vẫn giữ WAV cũ. [Kết quả `wav_boundaries`](verification_evidence/independent_reaudit/expanded/results.json) · [Trình đọc WAV](colab_factory/studio_core/colab_env.py#L233)
- **Nguyên nhân, bản sửa và nghiệm thu.** Fast path thiếu đối chiếu `fmt` với kích thước frame, dừng sớm ở chunk rỗng và tin số frame mà libsndfile tự rút ngắn trên RF64. Kiểm `fmt` hợp lệ, bước tiến header của chunk và EOF theo `ds64`. Thêm fixture cho bốn ca trên. WAV hợp lệ phải giữ đúng số frame, file lỗi phải bị chặn, và batch 24 WAV PCM im lặng vẫn có 0 lần gọi `ffprobe`. Xử lý cùng R03 vì validation WAV là tiền đề của quyết định tái sử dụng.

## 4 · Output Quality Comparison

Replay chạy từng notebook trên workspace riêng cho mỗi revision, cùng fixture và CPU, có mã render/mix/FFmpeg thật. TTS sinh tone xác định, còn các ca thay nguồn/ảnh dùng ASR và SDXL giả lập. Đo full decode từng stream, SHA-256 trên toàn bộ khung hình và PCM, số mẫu và hash dãy PTS/DTS/duration của packet. Bảng ghi số đo trước/sau khi bằng nhau. [Replay trước](verification_evidence/independent_reaudit/before_full/results.json) · [Replay sau](verification_evidence/independent_reaudit/after_full/results.json) · [So sánh giải mã](verification_evidence/independent_reaudit/media_compare.json) · [Khung hình đối chiếu](verification_evidence/independent_reaudit/before_after_frames.png)

| Workflow và mẫu | Resolution / fps | Video / audio (s) | LUFS-I / dBTP / LRA (LU) | Hình / PCM giải mã |
|---|---|---:|---:|---|
| NB01 Remake dọc | 1080×1920 / 24 | 6,000 / 6,000 | −13,82 / −9,48 / 4,5 | Hình khớp, PCM sai khác RMS −71,29 dBFS |
| NB01 Remake ngang | 1920×1080 / 24 | 6,000 / 6,000 | −13,82 / −9,48 / 4,5 | Hình khớp, PCM sai khác RMS −77,83 dBFS |
| NB01 ca lệch đuôi | 1080×1920 / 24 | 14,000 / 16,000 | −21,98 / −14,88 / 0,0 | Khớp cả hai |
| NB02 Horror | 1280×720 / 24 | 45,458 / 45,440 | −13,65 / −7,27 / 3,9 | Khớp cả hai |
| NB02 Compilation | 1280×720 / 24 | 90,917 / 90,920 | −13,67 / −7,27 / 3,9 | Khớp cả hai |
| NB03 Audiobook wave | 1280×720 / 24 | 58,792 / 58,784 | −15,05 / −4,01 / 2,5 | Khớp cả hai |
| NB03 Audiobook still | 1280×720 / 1 | 58,000 / 58,784 | −15,05 / −4,01 / 2,5 | Khớp cả hai |

- **PASS · Tính phát lại bằng decoder local.** Cả 14 file giải mã hình và tiếng đến hết với exit 0. So sánh trực quan frame lấy mẫu phù hợp với hash hình. PTS/DTS và packet duration giữ nguyên ở cả 7 cặp. Ca Remake lệch đuôi 2 s và Audiobook still lệch 0,784 s đã có trên baseline. Hai khác biệt timing này nằm ngoài remediation và được giữ trong backlog pipeline.
- **PASS · Intermediate artifacts trong phạm vi fixture.** ASS NB01, WAV mix NB02, WAV lời và master NB03, hai thumbnail preview, các sidecar SRT cuối và upload pack khớp byte. `step3_mixed_mode_a.wav` của NB01 khác byte, và PCM khác ở cả hai bản Remake. Số mẫu stereo giải mã vẫn là 577.536 cho mỗi file khi tính cả hai kênh. Nguyên nhân và mức nghe được của sai khác này **NOT VERIFIED**.
- **PASS · Đủ cue theo fixture.** Replay NB01 nạp hai cue trước khi render, rồi chạy một ca stale-edit riêng tạo SRT một cue ở cuối workspace. NB03 có bảy cue ở sidecar kết thúc. Đối chiếu artefact và timing cho các fixture có kết quả ổn định, còn ca R02/R03 cho thấy dữ liệu thực vẫn có thể sai ở nhánh phục hồi.
- **NOT VERIFIED · Chất lượng lời thoại sản xuất.** Đợt này chưa chạy VieNeu thật trên hai revision, chưa nghe A/B, chưa đo lip-sync theo lời nói thực hoặc kiểm định trên nhiều thiết bị. Bitstream, cue và loudness của fixture không đủ căn cứ phê duyệt lời thoại, giọng clone hoặc mức phù hợp chuẩn phát hành.

## 5 · Performance Comparison

Windows local, Python 3.11, FFmpeg 8.0.1, CPU encoder, 8 CPU logic và khoảng 15,73 GiB RAM. WAV dùng ba lượt, warm hash năm lượt. MP4 dùng năm lượt mỗi cấu hình, xoay thứ tự trên cùng file thuộc replay mới. Bảng dưới ghi trung vị wall time. [WAV trước S1A](verification_evidence/independent_reaudit/perf_pre_s1/results.json) · [WAV baseline](verification_evidence/independent_reaudit/perf_before/results.json) · [WAV sau sửa](verification_evidence/independent_reaudit/perf_after/results.json) · [MP4 từng lượt](verification_evidence/independent_reaudit/mp4_validation_benchmark.json)

| Phép đo cô lập | `07342e1` | `67a1ad7` | `06c3770` mặc định | `06c3770` full decode |
|---|---:|---:|---:|---:|
| 24 WAV im lặng | 0,0744 s · 0 ffprobe | 1,1304 s · 24 ffprobe | **0,0362 s · 0 ffprobe** | — |
| Warm checkpoint, hash 64 MiB | 0,000106 s | 0,0799 s | 0,0816 s | — |
| MP4 NB01 6 s, 1080p | — | 0,0445 s | 0,2401 s | 0,2447 s |
| MP4 Horror 45,46 s, 720p | — | 0,0672 s | 0,5609 s | 1,3346 s |
| MP4 Compilation 90,94 s, 720p | — | 0,0632 s | 0,6119 s | 2,6329 s |

**PASS · R08 microbenchmark.** Giảm khoảng 31,2 lần wall time so với baseline và nhanh hơn khoảng 2,1 lần so với trước S1A. Warm hash sau sửa gần baseline, với chi phí đọc 64 MiB vẫn cao hơn đường checkpoint trước S1A vốn chưa kiểm nội dung tương đương. **Chi phí validation MP4 đo được.** Trên Compilation, full decode tăng khoảng 2,02 s so với nhánh mặc định mới. `mark_done` cũng gọi `validate_media` sau publish ở các đường hiện tại, nên chi phí có thể lặp lại nếu chuyển sang kiểm đầy đủ ở cả hai nơi. Kiểm một lần gắn với đúng nội dung đã xác thực là phương án ưu tiên để thử.

| Stage end-to-end · một lượt mỗi revision | Wall s trước → sau | CPU-s quan sát trước → sau | RSS MiB lấy mẫu trước → sau |
|---|---:|---:|---:|
| NB01 dub | 0,837 → 0,367 | 0,875 → 0,172 | 108,6 → 108,5 |
| NB01 render dọc | 9,307 → 10,144 | 15,500 → 18,672 | 533,8 → 532,7 |
| NB02 TTS/timeline | 2,187 → 1,247 | 1,500 → 1,078 | 110,5 → 110,4 |
| NB02 render Horror | 19,847 → 32,853 | 62,797 → 90,859 | 356,5 → 355,7 |
| NB02 compilation tương thích | 0,348 → 1,221 | 0,250 → 3,078 | 117,9 → 162,2 |
| NB03 render wave | 16,822 → 22,275 | 50,953 → 60,953 | 389,8 → 390,8 |
| NB03 render still | 5,616 → 6,465 | 9,734 → 11,703 | 346,0 → 346,9 |

**NOT VERIFIED · Mức hồi quy end-to-end ổn định.** Số đo là một lượt mỗi revision, RSS lấy mẫu theo cây tiến trình và có thể bỏ qua đỉnh ngắn. Một phần lượt sau có workload kiểm thử khác cùng máy. Đã tách được chi phí validator bằng benchmark lặp. Mức chậm của toàn stage, bộ nhớ đỉnh trên job dài và VRAM vẫn cần lượt đo riêng. Protocol là lặp tối thiểu năm cặp xen kẽ cùng input, CPU/GPU và storage. Tách cold/warm, thời gian render, validation, số lần gọi encoder/decoder, CPU-s, peak RSS và I/O. Báo từng lượt và trung vị. [Số đo stage](verification_evidence/independent_reaudit/media_compare.json)

## 6 · Environment Verification Matrix

| Môi trường hoặc mục | Trạng thái | Phạm vi kết quả hoặc protocol cần chạy |
|---|---|---|
| Windows local, CPU và ổ đĩa local | **PASS** | Đã chạy regression, hai OS process, hard kill, replay và benchmark. Các gate chức năng FAIL được ghi riêng ở ma trận R01–R08. |
| Linux local hoặc CI | **NOT VERIFIED** | Chạy suite và expanded trên filesystem local. Bắt buộc chạy `fcntl`, kill writer trước replace, mở lại checkpoint và thử force unlock với hai PID thật. Lưu exit, token, hash, revision và số lần publish. |
| Colab Free CPU/T4 | **NOT VERIFIED** | Chạy ba notebook từ runtime mới và resume ở runtime thứ hai. Cắt phiên khi render, khi artifact đã staging và khi checkpoint ghi. Với T4, ghi log encoder có dùng `h264_nvenc`, GPU/VRAM và full decode các MP4. |
| Google Drive FUSE hai phiên Colab | **NOT VERIFIED** | Dùng thư mục test dùng chung qua hai mount độc lập. Cho A/B cùng claim, xác nhận chỉ một writer publish. Ngắt A, force unlock từ B và thử writer cũ trở lại. Đọc lại Drive từ cả hai runtime sau remount, đối chiếu token, revision, digest và artifact. Lặp cả khi chuyển khóa và replace lỗi. |
| Kaggle GPU | **NOT VERIFIED** | Chạy fresh/resume trên storage thực tế của workflow Kaggle và ghi rõ mount. Kiểm CPU fallback, GPU path, tách session mới và đo lại logic khóa/publish ở mỗi đường lưu sử dụng. |
| ASR, SDXL, VieNeu preset/clone và job 45–180 phút | **NOT VERIFIED** | Chạy một fixture thật mỗi notebook và MP4 45, 90, 180 phút. Đo phân đoạn/đủ lời theo transcript, nghe A/B ở đầu/giữa/cuối, kiểm drift, LUFS-I/dBTP/LRA và decode A/V toàn bộ. Lặp benchmark validation trên local và volume đích. |

## 7 · Remaining Risks

- **FAIL đã xác minh.** R05 và RA06 cần sửa để pilot resume đáng tin trong cùng notebook hoặc sau khi ngắt. RA07 có thể làm đổi chuông đầu chương mà nguồn không đổi. R08 cần hoàn thiện cùng R03. Các phát hiện này được xếp sau bốn lỗi P0 theo ảnh hưởng release gate.
- **NOT VERIFIED.** Semantics khóa/rename qua mount từ xa, hiệu năng dài hạn, NVENC, độ ổn định model thật và đánh giá nghe. Các ca lỗi được chứng minh ở Windows local cần tái chạy trên các môi trường sử dụng thực tế ở §6.
- **Đã quan sát ở cả hai revision.** Phần đuôi video Remake và Audiobook still, cùng luồng Horror fresh yêu cầu file kịch bản hoặc bật sample. Hai stage REPLAY ghi `ERROR` giống nhau ở hai revision cho ca parser input lỗi và fresh Horror thiếu kịch bản. Chúng được giữ theo backlog đã có, tách khỏi lỗi mới của remediation.

## 8 · Release Blockers và kết luận

| Thứ tự | Gate | Điều kiện đóng |
|---:|---|---|
| 1 | **R01 / RA01 · FAIL** | Thu hồi quyền ghi có hiệu lực ở checkpoint và tại publish. Vượt ca hai tiến trình, force unlock, stale writer, hard kill và giữ được master. |
| 2 | **R02 / RA02 · FAIL** | Lineage nguồn/transcript/cue chống được mất transcript và thay đổi chỉ về hình thức. Vượt cả B2/B3, warm hit và manual rebind. |
| 3 | **R03 / RA03 · FAIL** | Cache không có receipt hợp lệ phải dựng lại phần bị ảnh hưởng. Vượt các ca interruption và cùng size/mtime qua ba notebook. Sửa các đường WAV validator liên quan ở RA08. |
| 4 | **R04 / RA04 · FAIL** | Final MP4 chỉ publish khi giải mã thành công stream bắt buộc. Giữ master trong cả 14 ca lỗi kiểm thử và báo chi phí validation lặp. |

**Local Acceptance — FAIL.** Giữ S1A/S1B ở remediation cho tới khi bốn cổng trên đạt trên revision mới, 25 test cũ chạy lại xanh và các ca mở rộng được chuyển thành regression chạy được qua entry point. Dùng các acceptance criteria ở §3 để xác minh bản sửa.

**Production Readiness — FAIL để phê duyệt, kiểm thử môi trường NOT VERIFIED.** Sau khi local gate đạt, chạy protocol trên môi trường đích. Quyết định hiện tại là **chưa chuyển sang giai đoạn S2 theo cổng phát hành S1A/S1B**.

### Chạy lại bằng chứng độc lập

```powershell
$env:Path = 'C:\Users\Admin\AppData\Local\Microsoft\WinGet\Links;' + $env:Path
$env:HF_HUB_OFFLINE = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTEST_ADDOPTS = '-p no:cacheprovider'
$py = 'C:\Users\Admin\AppData\Local\Programs\Python\Python311\python.exe'
$ev = 'verification_evidence/independent_reaudit'
& $py colab_factory/tests/run_regression.py -v
Push-Location "$ev/scratch/baseline"
& $py -m pytest colab_factory/tests/test_p0_remediation.py
Pop-Location
& $py "$ev/expanded_checks.py" "$ev/expanded_rerun"
& $py "$ev/expanded_checks.py" "$ev/extras_rerun" --extras-only
& $py "$ev/compare_and_bench.py" benchmark
& $py "$ev/compare_and_bench.py" compare
```

Để tạo lại scratch cho RED, trích `git archive 67a1ad7` tại thư mục trống, chép nguyên `test_p0_remediation.py` vào `colab_factory/tests` của scratch rồi chạy với `rootdir` hoặc working directory của baseline. Để chạy lại harness, dùng [review_checks.py](verification_evidence/independent_s1ab/review_checks.py) với `--factory` trỏ đến `colab_factory` của revision tương ứng, `--mode adversarial|performance|replay` và `--output` là thư mục trống. Dữ liệu và log nằm ở [thư mục bằng chứng local](verification_evidence/independent_reaudit/).
