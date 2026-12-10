# Independent Review và Adversarial Testing · S1A/S1B

**Ngày kiểm thử** 09/12/2026, giờ Việt Nam  
**Đối chiếu** `07342e1` trước thay đổi → `076f421` S1A → `0b1ed61` S1B. HEAD `67a1ad7` thêm báo cáo của Agent 1.  
**Quyết định** **FAIL ở cổng P0.** Staging bảo toàn master với các lỗi kill/replace đã chạy. Checkpoint vẫn có thể mất cập nhật hoặc báo hoàn tất khi lời lồng hay MP4 không đạt. Chưa nên chốt S1A/S1B là đã nghiệm thu.

16/16 test Agent 1 chạy lại đạt. Bảy kịch bản adversarial bổ sung và hai phép đo vi mô cho thấy **8 phát hiện**, trong đó **4 lỗi P0**. Mã production được giữ nguyên trong đợt review. Ký hiệu `NBxx cN:Lx` đếm cell từ đầu notebook, gồm cell Markdown, rồi đếm dòng trong chính cell đó. [Kế hoạch nghiệm thu](IMPLEMENTATION_PLAN.md) · [Báo cáo Agent 1](IMPLEMENTATION_REPORT_S1A_S1B.md) · [Log 16 test](verification_evidence/independent_s1ab/agent_suite_rerun.txt) · [Ca kiểm thử độc lập](verification_evidence/independent_s1ab/review_checks.py) · [Kết quả adversarial](verification_evidence/independent_s1ab/adversarial/results.json)

## Ma trận nghiệm thu

| Hạng mục | Kết quả | Phạm vi bằng chứng |
|---|---|---|
| **T01 · Bảo toàn từng MP4 khi tiến trình con bị dừng, probe hoặc replace lỗi** | **PASS** | Chạy lại ca NB01/NB02/NB03, lần đầu lỗi, lần thử lại và lỗi thay file. Master cũ giữ nguyên trong các ca này. Giới hạn là fault được test ghi nhận qua exit code và hash. |
| **T01 · Kill cả kernel, dọn staging còn sót và resume trên Drive** | **NOT VERIFIED** | Rerun suite dừng FFmpeg con. Các ca mất kernel thật hoặc drivefs chưa chạy. |
| **T02 · WAV rác/cắt đuôi, ảnh hỏng, MP4 thiếu track** | **PASS** | Từ chối đầu vào hỏng trong suite, gồm WAV 16 byte và WAV cắt 4.096 byte. |
| **T02 · MP4 đủ header, hỏng packet ở đuôi tại đường publish mặc định** | **FAIL** | Probe thành công, staging thay master và checkpoint đánh dấu done dù full decode thất bại. Xem R04. |
| **T03 · Fingerprint theo thứ tự, warm hit, chỉnh dịch/script/giọng theo đường thông thường** | **PASS** | Suite khẳng định thứ tự list, hash thay nội dung, sidecar mất và TTS/render call count. Harness replay đối chiếu lại thay SRT và kịch bản. Phạm vi này dùng mock TTS. |
| **T03 · Một writer trên đường chạy notebook thật; ghi đồng thời local** | **FAIL** | Lock từ chối ở API riêng nhưng c3 của cả ba notebook vẫn vào cùng job. Cả hai save cùng báo thành công dưới interleaving có kiểm soát, một cập nhật biến mất. Xem R01. |
| **T03 · Phục hồi với dữ liệu JSON sai shape** | **FAIL** | Có PASS với `{"steps": []}` và migration v1 cơ bản. V2 sai shape tầng artifact hoặc revision âm vẫn làm job dừng. Xem R06. |
| **T03 · Nội dung nguồn, cache con, ảnh cũ và asset đã bỏ** | **FAIL** | SRT cũ được gắn vào nguồn mới; WAV con bị cắt vẫn dùng; nền fallback v1 đi vòng qua SDXL; chuông đã xóa vẫn đi vào audio. Xem R02, R03, R05, R07. |
| **B11a · Chạy lại bộ regression của Agent 1** | **PASS** | 16/16 đạt trong 54,82 s với Python 3.11.0, pytest 9.2.0 và FFmpeg 8.0.1. |
| **B11a · Khả năng bắt lỗi có tác động P0** | **FAIL** | Test lock là lời gọi trực tiếp, hai `_save()` được gọi tuần tự. Ca MP4 cắt đuôi dùng `full_decode=True` dù publish mặc định là `False`. Ca đổi video đặt source meta trực tiếp và không chạy lại ASR. Ca fallback kiểm ảnh đã có metadata v2. |
| **Hiệu năng · Tạo 24 WAV im lặng** | **FAIL** | Đã đo thêm 24 process ffprobe cho 24 WAV nhỏ. Median 0,069 s → 1,126 s local. Xem R08. |
| **Hiệu năng · Job dài, Drive I/O và VRAM** | **NOT VERIFIED** | Số đo local là mô tả stage hoặc microbenchmark, chưa có job 45–180 phút, phân bố thời gian trên Drive hoặc số đo T4. |
| **Chất lượng · Đường mix/render trên mẫu đối chiếu** | **PASS** | 14 MP4 đều full decode thành công, 7/7 cặp có nội dung hình giải mã giống nhau. Các mẫu Remake khác audio ở mức dư RMS dưới −74 dBFS, vẫn cùng số mẫu, loudness và true peak. Cặp Horror dùng lại giọng VieNeu thật có audio và hình giải mã giống nhau. Phạm vi là mẫu đã đo. |
| **Chất lượng sản phẩm · Chấp nhận phát hành** | **NOT VERIFIED** | Chưa tái tổng hợp giọng thật trên revision này, nghe trên hai thiết bị, kiểm chất lượng job dài hoặc chạy qua phiên Colab thực địa. |
| **E1/U01–U05 · Drive, Kaggle, NVENC, SDXL, ASR thật, voice clone/GPU và các job dài** | **NOT VERIFIED** | Kiểm thử Windows CPU không suy ra các nhánh này. ASR/SDXL trong test lỗi dùng stub được ghi rõ. |

## Các lỗi cần sửa trước khi đóng P0

### R01 · P0 · Khóa một writer chưa được áp dụng ở notebook

- **Tái hiện và bằng chứng** Giữ `JobWriterLock(JOB_DIR)`, rồi chạy cell Cấu hình từ môi trường mới với cùng tên job. NB01, NB02 và NB03 đều vào job. Tiếp theo, tạo hai `JobCheckpoint` từ revision 0. Đặt barrier ngay trước `os.replace` để cả hai đã đi qua kiểm tra revision. Hai lời gọi `mark_done` đều trả thành công, checkpoint chỉ còn một trong hai bước. [Kết quả `notebook_writers`](verification_evidence/independent_s1ab/adversarial/results.json)
- **Vị trí và nguyên nhân có thể** Cell cấu hình của cả ba notebook khởi tạo `JobCheckpoint` và gọi `summary()`, thiếu claim writer ở đường ghi thực tế. `checkpoint.py:221–241` so revision trước khi replace, tạo khoảng đua. Test `test_s1b_checkpoint_resume.py:98–126` kiểm lock khi gọi tay và chạy ghi tuần tự.
- **Ảnh hưởng** Mất cập nhật checkpoint trên Windows local ngay trong phạm vi hỗ trợ. Một phiên có thể ghi artifact của job trước khi xung đột được phát hiện, hoặc hai phiên cùng nhận đã hoàn tất.
- **Xác minh bản sửa** Chạy hai process hoặc hai session vào cùng đường notebook/job, chặn process thứ hai **trước khi nó sửa metadata, WAV hoặc MP4**. Chạy barrier test lại để chỉ một save được phép hoặc cả hai thay đổi được serialize. Chạy cùng job sau khi writer rời bình thường phải resume. Test riêng kill writer, cách lấy lại quyền ghi và Drive; không dùng TTL tự lấy lại lock khi writer có thể còn hoạt động.

### R02 · P0 · Thay nguồn Remake có transcript khác vẫn xuất lời Việt cũ

- **Tái hiện và bằng chứng** Tạo nguồn video 2,4 s, chạy NB01 c4→c5→c6 với SRT `Bản dịch cho nhà kho.`. Thay `input.mp4` bằng video khác cùng duration, đổi transcript của ASR mock từ `仓库` sang `机场`, chạy lại c4→c5→c6 và giữ file dịch cũ. MP4 mới có hash khác và decode được, dub WAV giữ nguyên hash và cue vẫn nói về nhà kho. `final_remake` trả done. FFmpeg trích và render thật; mock chỉ cung cấp transcript và TTS xác định. [Ca thử](verification_evidence/independent_s1ab/adversarial/results.json) · [MP4 xuất với bản dịch cũ](verification_evidence/independent_s1ab/adversarial/remake_source_lineage/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_16x9.mp4)
- **Vị trí và nguyên nhân có thể** NB01 c4:L27–39 và L72–76 cập nhật nguồn, transcript, prompt; c5:L23–37 khóa dub theo duration và chính các file dịch, thiếu quan hệ của bản dịch với lần ASR tương ứng. c6:L20–36 băm nguồn mới và dub cũ, chấp nhận cặp đó như đầu vào của một bản xuất mới.
- **Ảnh hưởng** Một lượt chạy đầy đủ có thể ghép hình mới với nội dung của video khác mà người vận hành vẫn thấy báo hoàn tất. Giữ TTS warm được khi chỉ đổi hình có chủ ý, nhưng khóa nội dung hiện tại cũng giữ warm khi transcript thay đổi.
- **Xác minh bản sửa** Khi định danh transcript/nguồn thay đổi theo chính sách đã chốt, Bước 2/3 báo đang chờ bản dịch gắn với transcript mới hoặc yêu cầu thao tác tái liên kết bản dịch một cách tường minh. Không ghi master mới hoặc đánh dấu done nếu chưa xử lý. Video mới cùng duration nhưng nội dung khác là ca đỏ bắt buộc. Thêm ca hình khác nhưng thoại thật sự tương đương và được xác nhận để giữ giá trị của cache.

### R03 · P0 · WAV con cắt đuôi được tái sử dụng và làm mất phần lời

- **Tái hiện và bằng chứng** Chạy NB01 c5 với một cue, cắt `dub_chunks/<fp>/line_0000_raw.wav` từ 76.844 xuống 12.500 byte, xóa sidecar SRT để buộc stage rebuild, rồi chạy lại c5. Validator từ chối WAV đã cắt nếu gọi trực tiếp. Qua notebook, TTS tái tạo **0 chunk**, điểm kết thúc cue giảm từ **0,889 xuống 0,174 s**, dub WAV đổi hash và `dub_vi` vẫn done. [Kết quả `resume_truncated_chunk`](verification_evidence/independent_s1ab/adversarial/results.json)
- **Vị trí và nguyên nhân có thể** `tts_vieneu.py:121–128,157–159` chỉ dựa vào `stat().st_size > 1000` và ghi raw WAV thẳng vào đích, NB01 c5:L42–50 bật reuse. Namespace đúng input không chứng minh file trong namespace đã ghi hoàn chỉnh; WAV cuối đã hợp lệ về container nên validator cấp stage không khôi phục phần lời bị mất. NB02 c6:L66–75 và NB03 c5:L119–122 có đường đọc FX dựa trên `exists()` riêng, chưa tái hiện hỏng ở mọi nhánh.
- **Ảnh hưởng** Gián đoạn hoặc file trung gian hỏng có thể thành file mới hợp lệ về định dạng nhưng mất lời. Phụ đề vẫn mang câu đầy đủ trong khi duration đã bị rút ngắn.
- **Xác minh bản sửa** Commit raw/FX có xác thực trước khi cache hit. Rebuild phải tái tạo đoạn lỗi hoặc báo lỗi theo chunk, giữ master cũ và không đánh dấu done với audio thiếu. Kiểm cả WAV cắt, WAV hợp lệ khác nội dung/cùng kích thước trong cache, tầng FX và chapter. Ca sạch cùng fingerprint vẫn giữ cache hit.

### R04 · P0 · MP4 lỗi cuối file có thể thay master tốt ngay trong đường staging

- **Tái hiện và bằng chứng** Tạo MP4 faststart H.264/AAC hợp lệ, mô phỏng staging mất phần đuôi khi còn 78% dữ liệu. Gọi `staged_output(..., kind="mp4")` như renderer, rồi `mark_done`. Probe thoát `0`, master cũ 200.971 byte bị thay bằng 156.757 byte, `ffmpeg -xerror` báo `corrupt input packet` và checkpoint trả `true`. Đây là fault injection vào ranh giới publish để kiểm điều kiện commit. [Kết quả `damaged_stage`](verification_evidence/independent_s1ab/adversarial/results.json)
- **Vị trí và nguyên nhân có thể** `colab_env.py:339–362,381–403` kiểm main metadata với `full_decode=False` mặc định; `video_renderer.py:154,198,306,373` dùng mặc định đó. Faststart đặt metadata ở đầu nên track và duration vẫn đọc được dù payload thiếu. `mark_done` lưu hash của file hỏng sau khi nó được publish.
- **Ảnh hưởng** Giá trị của atomic replace chỉ bảo toàn phiên bản cũ nếu kiểm tra trước commit phát hiện lỗi. Một file corrupt vẫn có thể đi vào bước xuất bản hoặc tiếp tục hit cache.
- **Xác minh bản sửa** Đưa đúng faststart bị cắt này qua đường publish của renderer hoặc fault injection sau khi FFmpeg trả thành công. Bản cũ phải giữ hash, first-run lỗi không có master, checkpoint không đánh dấu done. Validate được toàn bộ dữ liệu hoặc kiểm cấu trúc/packet đủ để bắt ca này với chi phí đã đo. Full decode thủ công vẫn hữu ích ở QA, nhưng bản vá phải chứng minh chính đường mặc định bảo vệ master.

## Các lỗi phục hồi và hiệu năng khác

### R05 · P1 · Fallback legacy bị nhận là ảnh thủ công; sửa headline lại sinh ảnh

- **Tái hiện** Ghi `scene_01.png` do `create_fallback_dark_bg` tạo và checkpoint v1 có output đó. Chạy NB02 c7 ở nhánh GPU với stub SDXL và hai scene. Chỉ `scene_02.png` được sinh, `scene_01` giữ nguyên fallback và stage vẫn done. Đổi riêng `THUMB_HEADLINE`, c7 gọi sinh lại `scene_02`. [Kết quả `image_resume`](verification_evidence/independent_s1ab/adversarial/results.json)
- **Vị trí và nguyên nhân có thể** NB02 c7:L17–28, L35–56 và L76–86 suy ảnh thủ công từ việc hash không khớp `generated_scene_hashes`. V1 chưa từng có bảng đó. Fingerprint của ảnh cảnh lại gộp headline/badge của thumbnail; đổi chữ làm miss cả stage ảnh.
- **Ảnh hưởng** Một tập chuyển từ CPU sang GPU có thể giữ ảnh nền fallback. Đổi chữ preview tốn thêm lượt SDXL và có thể thay hình đã duyệt. Trường hợp fallback v2 có record chứa hash đã qua suite, còn v1 đi đường khác.
- **Xác minh bản sửa** Migration hoặc resume sau ngắt phải đánh dấu ảnh legacy chưa rõ provenance; nền fallback đi đúng nhánh cần tái sinh hoặc yêu cầu xác nhận. Sửa chỉ headline/badge tạo lại thumbnail 320 px, số lần gọi SDXL bằng 0. Thử riêng ảnh tự cung cấp, seed đổi và một attempt bị dừng giữa hai ảnh.

### R06 · P1 · Checkpoint v2 sai shape lồng nhau hoặc revision âm không tự hồi phục

- **Tái hiện** Với v2 có `steps.old.outputs[0].path=null`, cấu hình gọi `summary()` gặp `TypeError`. Với v2 có `revision=-1` và các map hợp lệ, load dùng revision 0 trong bộ nhớ, lần ghi kế tiếp ném `ConcurrentCheckpointError` dù chỉ có một phiên. [Kết quả `bad_checkpoint`](verification_evidence/independent_s1ab/adversarial/results.json)
- **Vị trí và nguyên nhân có thể** `checkpoint.py:133–138,203–226,283–290,367–378` chỉ kiểm kiểu ở `steps/meta`, nót lại kiểu `path`; hai đường đọc không thống nhất revision âm.
- **Ảnh hưởng** Resume bị kẹt từ cell cấu hình hoặc ngay lần commit đầu. Người vận hành khó phân biệt schema hỏng với writer khác thật sự.
- **Xác minh bản sửa** Fixture có path `null`, loại/hash/size sai kiểu và revision âm phải được backup hoặc đánh dấu miss với thông báo rõ. Sau khi ghi hợp lệ, re-open và tiếp tục được bình thường. Ca concurrent thật vẫn được phân loại là xung đột.

### R07 · P2 · Xóa chuông Audiobook đổi fingerprint nhưng chuông vẫn còn

- **Tái hiện** Chạy NB03 với sách hai chương và `chuyen_chuong.wav`; xóa file nguồn, chạy lại c5. `book_fp` đổi, WAV cuối vẫn cùng SHA-256 và chương 2 vẫn bắt đầu ở 5,36 s. [Kết quả `chime_removed`](verification_evidence/independent_s1ab/adversarial/results.json)
- **Vị trí và nguyên nhân có thể** NB03 c5:L19–34, L43–49, L139–142. Nhánh copy khi file nguồn tồn tại đặt `_chime_48k.wav`; nhánh nối dùng file tạm cũ chỉ theo sự tồn tại. Cơ chế reuse sidecar chuông có từ trước và chưa được chặn bởi fingerprint mới.
- **Ảnh hưởng** Asset đã bỏ vẫn được dùng. Độ dài và điểm bắt đầu chương không phản ánh cấu hình thực tế.
- **Xác minh bản sửa** Kiểm trường hợp có, xóa, thay và thêm lại chuông. Không có nguồn thì không đưa `_chime_48k.wav` cũ vào `chap_wavs`, marker chương sau sớm đúng độ dài chuông đã bỏ. Khi thay WAV, fingerprint và audio cùng đổi; cache chương không phụ thuộc vẫn được dùng lại.

### R08 · P2 · Mỗi khoảng im lặng mới phát sinh một lần chạy ffprobe

- **Tái hiện** Ba lượt tạo 24 WAV im lặng 0,1 s cùng runtime và máy. Trước thay đổi: median **0,069 s**, **0** ffprobe. Sau thay đổi: **1,126 s**, **24** ffprobe, khoảng **16,2×** ở microbenchmark. Warm check của artifact nhị phân 64 MiB tăng từ khoảng **0,064 ms** lên **91,4 ms** median ở local; phần tăng này mua xác thực nội dung, cần tách khỏi chi phí probe có thể tránh. [Đo trước](verification_evidence/independent_s1ab/perf_before/results.json) · [Đo sau](verification_evidence/independent_s1ab/perf_after/results.json)
- **Vị trí và nguyên nhân có thể** `tts_vieneu.py:175–181` bọc từng silence/gap bằng staging. `colab_env.py:309–315` đọc cấu trúc RIFF, mở WAV với soundfile rồi spawn ffprobe, kể cả WAV chính tool vừa sinh. NB02 c6 còn gọi probe riêng ở các nhánh timeline.
- **Ảnh hưởng** Overhead lặp theo số cue và chapter. Chưa ngoại suy từ 24 file nhỏ sang claim render 1–3 giờ hoặc Drive I/O.
- **Xác minh bản sửa** Giữ staging và kiểm RIFF/sample cuối cho WAV do code nội bộ tạo, bỏ probe dư khi hợp đồng PCM đã biết hoặc dùng kết quả probe hiện có. Chạy lại ba lượt, kỳ vọng 0 ffprobe trên `make_silence_wav` và median ≤0,15 s với cùng fixture trên máy review. Đầu ra WAV hợp lệ/đúng PCM và ca cắt đuôi vẫn bị chặn. Đo warm hit cho job đại diện trước khi cân nhắc thay chính sách hash media lớn.

## Chất lượng video và hiệu năng workflow

### Phương pháp

Đọc diff từ baseline đến HEAD, đối chiếu 26 tệp với audit ban đầu. 25 tệp khớp SHA-256; `OFL.txt` chỉ khác LF và CRLF, nội dung sau chuẩn hóa khớp. Cặp chạy trước/sau lấy cùng `run_audit.py`, starter audio, ảnh/font, kịch bản và SRT. Python 3.11.0, NumPy 1.26.4, SoundFile 0.13.1 và FFmpeg/ffprobe 8.0.1 giữ giống nhau. Bản before lấy source từ commit baseline, chạy trong thư mục riêng. TTS tạo tone xác định trước; trình hiển thị IPython được mô phỏng vì môi trường local thiếu IPython. Các lần gọi mixer, renderer, phụ đề, probe và decode là thao tác thật. Đo stage theo wall time và dùng RSS lấy mẫu, mỗi revision một lượt nên thứ tự, cache hệ điều hành và tải nền có thể ảnh hưởng. Phép đo 24 đoạn silence và warm 64 MiB có lần lặp riêng. [Source và lệnh kiểm](verification_evidence/independent_s1ab/review_checks.py)

Với Python có numpy, soundfile, Pillow, pytest, psutil và FFmpeg/ffprobe trên `PATH`, chạy từ gốc workspace. Thư mục cho lượt adversarial mới phải chưa tồn tại. So trước/sau dùng `--mode replay`, với bản before lấy `colab_factory` và `studio` từ `git archive 07342e1` và đặt bản sao `audit_evidence/run_audit.py` dưới cùng gốc đã giải nén. Script so media nhận hai bộ tên `before_full` và `after_full`.

```powershell
python -B colab_factory/tests/run_regression.py
python -B verification_evidence/independent_s1ab/review_checks.py --output verification_evidence/independent_s1ab/adversarial_repeat
```

### Kết quả chất lượng trước/sau

| Cặp mẫu | Video / audio sau sửa | LUFS-I / dBTP qua hai revision | Kết quả đối chiếu |
|---|---:|---:|---|
| Remake 9:16 và 16:9 | 6,000 / 6,000 s | −13,82 / −9,48 | Hình, ASS đốt và duration khớp. Hash AAC đã giải mã khác; sai số RMS PCM là −75,79/−74,62 dBFS với cùng 577.536 mẫu PCM16 đan xen ở mỗi cặp. |
| Remake audio dài | 14,000 / 16,000 s | −21,98 / −14,88 | Hình và tiếng khớp giữa hai revision; lệch đuôi 2 s đã có ở baseline. |
| Horror và Compilation | 45,458 / 45,440 s; 90,916 / 90,920 s | −13,65 / −7,27; −13,67 / −7,27 | Hash MP4, hình và tiếng khớp từng cặp. |
| Audiobook A_wave và A_still | 58,792 / 58,784 s; 58,000 / 58,784 s | −15,05 / −4,01 | Hình, audio giải mã, SRT và upload pack khớp. A_still còn lệch 0,784 s như baseline. |
| Horror dùng lại giọng thật | Cropped WAV gốc 7,5 s, cùng 2 cảnh, nhạc, ambience và SFX | −13,93 / −3,94 | Hash hình và PCM giải mã khớp; `-xerror` giải mã cả hai. Test này so hậu kỳ dùng đoạn VieNeu WAV đã lưu từ audit trước. |

Ba frame đại diện kiểm bằng mắt cho bố cục giống nhau, gồm chữ nguồn vẫn lộ ở Remake 9:16 và sóng xanh ở Audiobook. Harness chạy ca đổi nội dung **sau khi** xuất rồi ghi lại SRT ngoại vi của NB01/NB02, nên hai file SRT cuối run không dùng làm bằng chứng so chất lượng của cùng MP4. ASS cháy của Remake được so riêng. Cặp Horror giọng thật dùng lại WAV xuất từ audit, chưa đo độ tự nhiên của một lần tổng hợp mới. [Ảnh đối chiếu](verification_evidence/independent_s1ab/before_after_frames.png) · [Hash track/stream](verification_evidence/independent_s1ab/media_compare.json) · [Sai khác PCM Remake](verification_evidence/independent_s1ab/audio_delta.json) · [Kết quả cặp Horror giọng thật](verification_evidence/independent_s1ab/real_voice/results.json) · [MP4 Horror sau sửa](verification_evidence/independent_s1ab/real_voice/after.mp4)

### CPU và RAM cùng đầu vào

| Stage | Wall trước → sau | Tổng RSS đỉnh lấy mẫu trước → sau |
|---|---:|---:|
| NB01 TTS fixture và xếp dub | 0,65 → 0,98 s | 109,3 → 108,4 MiB |
| NB01 mix + render 9:16 | 11,51 → 12,65 s | 533,3 → 533,9 MiB |
| NB02 TTS fixture + timeline | 1,32 → 2,27 s | 110,6 → 110,7 MiB |
| NB02 mix + render | 20,66 → 21,57 s | 353,4 → 354,5 MiB |
| NB03 TTS fixture + nối chương | 2,06 → 2,73 s | 111,5 → 110,4 MiB |
| NB03 mix + render A_wave | 20,02 → 20,78 s | 391,2 → 389,1 MiB |
| NB03 mix + render A_still | 6,31 → 7,19 s | 346,2 → 347,2 MiB |

Mẫu không ghi nhận tăng RSS đáng kể ở các stage liệt kê. Wall time tăng ở lượt này, rõ nhất theo tỷ lệ ở các stage nhiều WAV ngắn. Chỉ microbenchmark R08 tách riêng được chi phí phát sinh của ffprobe; mỗi stage thực là một lượt nên các chênh lệch nhỏ chưa đủ để kết luận mức chậm ổn định. File JSON lưu cả CPU-seconds lấy mẫu. [Run trước](verification_evidence/independent_s1ab/before_full/results.json) · [Run sau](verification_evidence/independent_s1ab/after_full/results.json)

## Phạm vi sửa và bàn giao

Đóng lần lượt R01–R04 bằng các test qua cell/entry point và giữ lại ca cũ đã xanh. R05/R06 cần có test migration/resume trước khi giao pilot Horror hoặc chạy trên thư mục công việc đã có dữ liệu. R07 là hành vi tồn tại từ trước mà mô hình fingerprint mới chưa xử lý. R08 là regression đo được của batch WAV nhỏ; tối ưu cục bộ có thể thực hiện sau khi giữ đúng hợp đồng dữ liệu.

Các lỗi Remake che chữ sai ROI, offset cue đầu, đồng bộ clip dài và AudioBook `A_still` lệch đuôi thuộc nhóm pipeline sau P0. Cần theo dõi trên các mục riêng trong kế hoạch, kể cả khi cả hai bản decode thành công. Kết quả local không xác nhận NVENC, Google Drive FUSE, Kaggle, chất lượng giọng clone hoặc thời gian xử lý thực địa.
