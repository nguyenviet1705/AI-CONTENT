# Baseline chất lượng AI Content Studio

**Ngày đo** 09/12/2026, giờ Việt Nam  
**Đối tượng** Ba notebook và module production hiện tại trên Windows CPU. Đây là đường cơ sở cho bộ mẫu ngắn dùng trong audit. Mục tiêu nghiệm thu nằm ở phần cuối.

## Điều kiện đo và khả năng tái lập

| Thành phần | Điều kiện quan sát |
|---|---|
| Máy | Windows 10 build 19044, Intel Core i5‑1145G7, 8 logical CPU, RAM khả dụng cho hệ điều hành 15,73 GiB. |
| Render | Python 3.12.16, FFmpeg/ffprobe 9.1 Essentials, `libx264` và AAC. Bản FFmpeg đã đối chiếu SHA‑256 của tệp ZIP từ nhà cung cấp build. FFmpeg có các filter `subtitles`/`drawtext`. Bản có sẵn đi kèm CapCut thiếu `libx264`. [Nguồn FFmpeg Windows](https://ffmpeg.org/download.html) · [Build Gyan](https://www.gyan.dev/ffmpeg/builds/) |
| GPU | Probe NVENC trả `false`. Bản CapCut báo không nạp được `nvcuda.dll`. Giao diện VieNeuTTS cũng hiển thị ONNX Runtime CPU. GPU utilization, encoder utilization và VRAM trên T4 chưa có số đo. |
| Cách chạy | Harness chạy nguyên văn các cell Python nghiệp vụ của từng notebook bằng `exec` và môi trường workspace riêng. Cell setup Colab được thay bằng setup kiểm thử local, NVENC tắt, NB02 bật cờ demo cho lượt thành công. NB01 dùng video ngang 6 s và SRT Việt hai cue do audit viết. NB02 và NB03 dùng nội dung demo trong notebook. |
| Phép đo | `perf_counter` đo wall time cả stage. `psutil` lấy mẫu khoảng 20 ms tiến trình Python và tiến trình con, ghi RSS đỉnh cùng thời điểm và CPU user+system tích lũy quan sát được. CPU-seconds có thể thiếu phần cuối của tiến trình ngắn; RSS lấy mẫu có thể bỏ qua đỉnh. Tổng RSS có thể đếm trùng trang chia sẻ. Một lượt mỗi kịch bản, còn hiệu ứng warm-up/cache và tải nền. |
| Kiểm tra media | `ffprobe` đọc stream và duration. FFmpeg `-xerror` decode toàn bộ file; `loudnorm=print_format=json` đo loudness trên âm thanh đã encode, lấy `input_i`, `input_tp`, `input_lra`. Kiểm trực quan frame chọn lọc và thumbnail 320 px. |
| Dấu vết | [Harness](audit_evidence/run_audit.py), [kết quả tone fixture](audit_evidence/fixture/results.json), [log tone fixture](audit_evidence/fixture_console.txt), [SHA‑256 trước](audit_evidence/fixture/production_sha256_before.json), [SHA‑256 sau](audit_evidence/fixture/production_sha256_after.json). Hash khớp trên 26 file trong tập đo, gồm notebook, Python, font, config và tài liệu đầu vào. |

Chạy lại harness này với hai executable FFmpeg trên `PATH` và các gói `numpy`, `soundfile`, `scipy`, `Pillow`, `psutil`, `IPython`. Cài thêm `vieneu==3.8.6` nếu chạy TTS thật. Thư mục output phải mới. Không cần upload dữ liệu hay cài thư viện vào Python hệ thống.

```powershell
python -B audit_evidence/run_audit.py audit_evidence/fixture_repeat --mock-tts
python -B audit_evidence/run_audit.py audit_evidence/voice_repeat --int8
```

### Mẫu đã dựng bằng giọng VieNeu-TTS thật

Chạy thêm cả ba notebook với VieNeu-TTS 3.8.6, ONNX Runtime 1.32.0 và mô hình INT8 có sẵn trong cache. Kiểm tra riêng init mặc định của wrapper khi offline cho lỗi thiếu `onnx_update/vieneu_prefill.onnx` trong cache. Harness chỉ đổi `precision` lúc gọi SDK sang `int8`; tách chunk, gọi TTS, ghi WAV, timeline, trộn và render vẫn qua code production. Bản Remake dùng Hải Đăng; Horror có Quang Sơn và Hải Đăng; Audiobook dùng Thiền Tâm Đức. Model đã cache có revision `b5daee790bf7f94da74232259b4d8388dd2b80a7`. [Kết quả và hash media](audit_evidence/vieneu_cpu/results.json) · [Log run](audit_evidence/vieneu_cpu_console.txt) · [Log init mặc định offline](audit_evidence/tts_default_console.txt)

| Mẫu MP4 có giọng thật | Video / audio (s) | LUFS-I | dBTP | Dung lượng | Decode |
|---|---:|---:|---:|---:|---|
| [Remake 9:16](audit_evidence/vieneu_cpu/workspace/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_9x16.mp4) | 6,000 / 6,000 | −14,56 | −4,44 | 0,18 MB | OK |
| [Remake 16:9](audit_evidence/vieneu_cpu/workspace/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_16x9.mp4) | 6,000 / 6,000 | −14,56 | −4,44 | 0,18 MB | OK |
| [Horror](audit_evidence/vieneu_cpu/workspace/jobs/02_horror/EP001/EP001_HORROR_MASTER.mp4) | 51,042 / 51,051 | −14,81 | −3,74 | 18,84 MB | OK |
| [Compilation](audit_evidence/vieneu_cpu/workspace/jobs/02_horror/EP001/compilation.mp4) | 102,093 / 102,123 | −14,84 | −3,74 | 37,69 MB | OK |
| [Audiobook A_wave](audit_evidence/vieneu_cpu/workspace/jobs/03_audiobook/TRUYEN_01/AUDIOBOOK_wave.mp4) | 77,000 / 76,983 | −15,61 | −4,02 | 5,55 MB | OK |
| [Audiobook A_still](audit_evidence/vieneu_cpu/workspace/jobs/03_audiobook/TRUYEN_01/TRUYEN_01_AUDIOBOOK.mp4) | 76,000 / 76,983 | −15,61 | −4,02 | 4,18 MB | OK, duration lệch |

Ba bản thường dùng đạt mục tiêu loudness đề xuất trong bộ mẫu này. Ba SRT có lần lượt 2, 5 và 7 cue, với 0 cue ngược/chồng trên mỗi file. Điều đó xác nhận được định dạng và thời lượng ở các giao phẩm thử, còn độ tự nhiên của giọng và chất lượng nghe trên thiết bị phát vẫn chờ phiên nghe. [Trích đoạn âm thanh Horror](audit_evidence/extra/horror_listen_sample.mp3) · [Kiểm SRT](audit_evidence/extra/extra_results.json)

| Stage có giọng thật | Wall (s) | CPU-s lấy mẫu | RSS đỉnh tổng (MiB) | RTF |
|---|---:|---:|---:|---:|
| NB01 TTS + dub/timeline | 10,20 | 12,89 | 660 | 1,70 |
| NB01 mix + render 9:16 | 15,06 | 22,62 | 601 | 2,51 |
| NB01 mix + render 16:9 | 2,47 | 6,28 | 568 | 0,41 |
| NB02 TTS + timeline | 40,93 | 96,52 | 1.781 | 0,83 |
| NB02 mix + render | 22,30 | 82,73 | 441 | 0,44 |
| NB03 TTS + nối chương | 57,55 | 131,31 | 2.126 | 0,77 |
| NB03 mix + thumbnail + A_wave + gói đăng | 26,62 | 76,05 | 458 | 0,35 |
| NB03 mix + thumbnail + A_still + gói đăng | 5,58 | 10,34 | 440 | 0,07 |

RTF của stage TTS dùng thời lượng WAV của stage đó, gồm khởi tạo model và xử lý timeline hoặc nối chương. NB03 có đỉnh RAM quan sát khoảng 2,08 GiB khi tổng hợp và nối sách nói dài khoảng 75 s. Ở mẫu Audiobook 77 s, `A_still` tiết kiệm 21,04 s hậu kỳ so với `A_wave`, đổi lại video track ngắn hơn audio 0,983 s. Các số đo mô tả một lượt ngắn trên máy hiện tại.

## Media đã đo với tone fixture

Bộ mẫu đầu tiên thay đúng phần phát âm VieNeu-TTS bằng tone xác định trước. Timeline, mixer, phụ đề, hình, thumbnail và renderer là code sản phẩm. Tone hữu ích để tái hiện lỗi pipeline và đo kỹ thuật; số LUFS dưới đây mô tả các mẫu đã chạy.

| Mẫu MP4 | Khung hình | Video / audio (s) | LUFS-I | dBTP | Dung lượng | Decode |
|---|---|---:|---:|---:|---:|---|
| [Remake 9:16](audit_evidence/fixture/workspace/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_9x16.mp4) | 1080×1920 · 24 fps | 6,000 / 6,000 | −13,81 | −9,51 | 0,18 MB | OK |
| [Remake 16:9](audit_evidence/fixture/workspace/jobs/01_remake/CN_VIDEO_01/CN_VIDEO_01_REMAKE_MODE_A_16x9.mp4) | 1920×1080 · 24 fps | 6,000 / 6,000 | −13,81 | −9,51 | 0,18 MB | OK |
| [Remake audio dài hơn hình](audit_evidence/fixture/workspace/jobs/01_remake/CN_VIDEO_01/drift.mp4) | 1080×1920 · 24 fps | 14,000 / 16,000 | −21,98 | −14,89 | 0,45 MB | OK, duration lệch |
| [Horror](audit_evidence/fixture/workspace/jobs/02_horror/EP001/EP001_HORROR_MASTER.mp4) | 1280×720 · 24 fps | 45,458 / 45,440 | −13,65 | −7,27 | 16,77 MB | OK |
| [Compilation](audit_evidence/fixture/workspace/jobs/02_horror/EP001/compilation.mp4) | 1280×720 · 24 fps | 90,917 / 90,920 | −13,66 | −7,27 | 33,54 MB | OK |
| [Audiobook A_wave](audit_evidence/fixture/workspace/jobs/03_audiobook/TRUYEN_01/AUDIOBOOK_wave.mp4) | 1280×720 · 24 fps | 58,792 / 58,784 | −15,05 | −4,07 | 3,62 MB | OK |
| [Audiobook A_still](audit_evidence/fixture/workspace/jobs/03_audiobook/TRUYEN_01/TRUYEN_01_AUDIOBOOK.mp4) | 1280×720 · 1 fps | 58,000 / 58,784 | −15,05 | −4,07 | 3,21 MB | OK, duration lệch |

Các MP4 trên dùng H.264 `yuv420p` và AAC 48 kHz. Ghi nhận giá trị từng track vì duration container có thể dựa vào track dài hơn. Mẫu `drift.mp4` gọi thẳng renderer với 16 s audio kiểm thử và không qua mixer. Dung lượng MB dùng hệ thập phân. [Dữ liệu probe, decode và loudness](audit_evidence/fixture/results.json)

### Kiểm tra khung hình và giao phẩm

- **Remake** Sub cháy tiếng Việt hiện đúng dấu, có nền tương phản và đọc được trên frame gốc. Dòng chữ kiểm thử trên foreground 16:9 vẫn còn nguyên trong video dọc. Ở video ngang, dải blur để lộ một số nét trên của dòng chữ. [Khung dọc tại 1 s](audit_evidence/fixture/remake_9x16_1s.png) · [Khung ngang tại 1 s](audit_evidence/fixture/remake_16x9_1s.png)
- **Horror** Output bật film grain, viền tối và chuyển động trên nền tạo sẵn. Cả hai PNG scene có cùng hash. Thumbnail chuẩn 320×180 đọc được dòng chính có dấu; ảnh nền tối trừu tượng nên chưa đánh giá scene POV, continuity hoặc chiều sâu hình kể chuyện. Có sidecar CC tách riêng. [Khung 7 s](audit_evidence/fixture/horror_7s.png) · [Thumbnail 320 px](audit_evidence/fixture/workspace/jobs/02_horror/EP001/EP001_thumbnail_preview_320px.png) · [SRT](audit_evidence/fixture/workspace/jobs/02_horror/EP001/EP001_subtitles_cc.srt)
- **Audiobook** Mẫu `A_wave` có chữ và waveform trên nền bìa tối, `A_still` có tiêu đề đọc được ở frame đã xem. Tựa chính của thumbnail giữ đủ dấu; nhãn phụ bị cắt sau `NGHE`. Có SRT và gói upload hai chương; gói mới được xem dưới dạng artifact. [Khung A_wave](audit_evidence/fixture/audiobook_wave_7s.png) · [Khung A_still](audit_evidence/fixture/audiobook_still_1s.png) · [Thumbnail 320 px](audit_evidence/fixture/workspace/jobs/03_audiobook/TRUYEN_01/TRUYEN_01_thumbnail_preview_320px.png) · [Gói upload](audit_evidence/fixture/workspace/jobs/03_audiobook/TRUYEN_01/TRUYEN_01_youtube_upload_pack.txt)
- **VieNeuTTS Windows v0.4.1** Quan sát màn hình Cài đặt và Tạo giọng đọc. Có điều hướng riêng, nhãn tiếng Việt, đếm từ/ký tự, ước tính thời lượng, chọn giọng, xem trạng thái backend, phát và xuất WAV. Kiểm tra UI dừng ở mức quan sát điều khiển và trạng thái vì ứng dụng đang mở bản nháp người dùng. Những đặc điểm này thuộc ứng dụng Windows đi kèm, còn giao diện Colab được đánh giá theo cell/form và luồng chạy script local.

### Kiểm tra bổ sung có đầu vào độc lập

| Ca kiểm thử | Số đo hoặc quan sát |
|---|---|
| Mute nhạc và giữ ambience Horror | Tone music 3.115 Hz giảm từ −41,18 dBFS xuống dưới −129 dBFS trong cửa sổ mute rồi trở lại −41,18 dBFS. Tone ambience vẫn ở −47,18 dBFS trong cùng cửa sổ. Đây là biên độ thành phần tần số trên một kênh, không phải loudness toàn đoạn. |
| Căn mốc SFX Horror | Tone SFX 4.320 Hz ở −113,19 dBFS trong cửa sổ ngay trước mốc 2,000 s và −33,18 dBFS trong cửa sổ 2,005–2,020 s. Kiểm tra xác nhận SFX hiện diện ngay sau cue trên fixture này. |
| Ducking Remake | Tone music 3.115 Hz ở −39,37 dBFS trước thoại, −52,83 dBFS khi có thoại và −39,37 dBFS sau thoại, suy khoảng 13,46 dB trong ca này. |
| Định dạng sách | TXT, DOCX và PDF text đọc được chương mục cơ bản. EPUB có spine `Chương 1 → Chương 2` trở thành `Chương 2 → Chương 1`. PDF ảnh cho 0 chương. |
| Gián đoạn render | Sao chép một MP4 đã decode hợp lệ, chạy A_wave ghi vào đường dẫn bản sao và dừng đúng FFmpeg của ca thử sau khi file đích bị mở lại. Bản sao từ 5.545.194 byte xuống 0 byte; `ffprobe` báo `moov atom not found`. File MP4 dùng làm nguồn sao chép vẫn còn. |

[Kết quả số và lỗi FFmpeg](audit_evidence/extra/extra_results.json) · [Mã tái lập](audit_evidence/quality_checks.py)

### CPU, RAM và tốc độ bản tone fixture

| Stage | Wall (s) | CPU-s lấy mẫu | RSS đỉnh tổng (MiB) | RTF |
|---|---:|---:|---:|---:|
| Tạo 13 asset starter + setup workspace | 18,74 | 10,73 | 255 | — |
| NB01 dub/timeline | 0,81 | 0,73 | 118 | — |
| NB01 mix + render 9:16 | 17,58 | 26,66 | 534 | 2,93 |
| NB01 mix + render 16:9 | 3,62 | 8,78 | 500 | 0,60 |
| NB02 TTS fixture + timeline | 2,82 | 2,38 | 118 | — |
| NB02 ảnh fallback + thumbnail | 1,78 | 0,97 | 124 | — |
| NB02 mix + render Horror | 25,74 | 91,62 | 352 | 0,57 |
| NB02 ghép 2 clip cùng cấu hình | 0,51 | 0,59 | 127 | 0,006 |
| NB03 TTS fixture + nối chương | 2,06 | 1,67 | 124 | — |
| NB03 mix + thumbnail + A_wave + gói đăng | 23,42 | 63,20 | 360 | 0,40 |
| NB03 mix + thumbnail + A_still + gói đăng | 4,65 | 8,73 | 344 | 0,08 |

RTF bằng thời gian wall chia thời lượng thành phẩm. Stage có RTF gồm các bước ghi trong bảng. Quan sát tại cùng lượt, `A_still` mất khoảng một phần năm wall time của `A_wave`. Kết quả `9:16` và `16:9` chạy theo thứ tự, nên số đo chưa cô lập ảnh hưởng của tỉ lệ khung hình khỏi tải nền và warm-up. [Mẫu CPU/RSS theo stage](audit_evidence/fixture/results.json)

## Mức phủ kiểm thử

| Chặng | Đã chạy | Còn mở |
|---|---|---|
| NB01 đầu vào | Video kiểm thử có track AAC, SRT thủ công, JSON/SRT trùng và timestamp ngược | Tải URL có quyền, Faster-Whisper Hoa ngữ, Demucs, prompt dịch thực, đa part đủ/thiếu, VFR/rotation |
| NB01 dựng/mux | 9:16, 16:9, blur mặc định, tiếng và sub Việt, nguồn hình ngắn hơn audio | `crop_zoom`, safe area thực trên app mục tiêu, đo drift theo marker trong clip động, đo ducking theo stem |
| NB02 editorial và audio | Prompt pack offline, lỗi thiếu `final_script.md` ở cấu hình mặc định, demo, thẻ radio/mute/SFX/scene, MP4/SRT, cache stale, đo mute và onset trên tone | Outlier từ URL, QA kịch bản đầy đủ, cảnh ngắn, CCTV với text edge case |
| NB02 hình và compilation | Fallback CPU, hash ảnh, thumbnail, ghép clip đồng nhất và bỏ qua tập thiếu | SDXL trên T4, ảnh người dùng/vùng an toàn nhiều bối cảnh, concat lệch codec/fps/track, chuyển cảnh theo frame |
| NB03 | TXT hai chương, nhạc/chuông, WAV, waveform/still, SRT, thumbnail và upload pack; smoke DOCX/EPUB/PDF/scan | Gold corpus lớn, dual voice/clone, chương thiếu hoặc dài bất thường, job 1–3 giờ |
| Phục hồi | Input thay sau checkpoint, media hỏng, shape JSON sai, hai writer từ snapshot cũ, dừng FFmpeg khi đích đã mở | Kill trước/sau checkpoint commit, Drive mất kết nối, disk full, concurrent render, NVENC lỗi sau probe và fallback |
| UI và review | Đọc form notebook, quan sát app WAV Windows và xem frame/thumbnail local | Phiên Colab thực tế, điều hướng bàn phím, test thao tác người mới, nghe trên loa/tai nghe, đối chiếu platform overlay |

`OK` trong JSON nghĩa là ca công cụ chạy xong và đã ghi quan sát. Ví dụ ca tái hiện checkpoint có `OK` đồng thời ghi `invalid_media_marked_done=true`. Baseline chưa đo phần trăm line/branch coverage.

## Cổng nghiệm thu đề xuất

Các ngưỡng này là mục tiêu kỹ thuật để xác nhận khi bắt đầu sửa. Cần đối chiếu yêu cầu kênh và thiết bị phát trước khi khóa preset phát hành.

| Hạng mục | Tiêu chí mục tiêu | Cách xác nhận |
|---|---|---|
| Media hợp lệ | 1 stream video và 1 stream audio theo preset; H.264/AAC 48 kHz ở bản xuất; decode lỗi 0; đúng tỉ lệ khung hình, SAR, fps, duration. | Probe theo stream, full decode, theo dõi PTS/DTS, sample rate, 3 keyframe ở đầu/giữa/cuối, kiểm tra faststart. |
| Đồng bộ | Với mẫu 24 fps, lệch duration track ≤ 1 frame + 1 AAC packet. Cue khớp lời trong ≤100 ms ở mẫu có marker; SFX onset ±20 ms với fixture. Mốc chapter lệch ≤1 s so với điểm bắt đầu chương. | Fixture có clap/tone/flash và cue ground truth; kiểm packet cuối của 1 fps và chạy qua hai player mục tiêu. |
| Âm thanh | Master đề xuất Horror/Remake −14 LUFS-I ±1 LU; Audiobook −16 LUFS-I ±1 LU; true peak AAC ≤−1 dBTP. Đối thoại rõ, chuyển đoạn/silence/SFX có chủ đích. | EBU R128 hoặc `loudnorm` hậu encode; nghe đầu/giữa/cuối và đoạn ồn nhất bằng tai nghe và loa điện thoại. So với stem kèm đo attenuation trong vùng mute/duck. |
| Chữ và hình | Không còn chữ nguồn đọc được trong ROI yêu cầu; tối đa hai dòng phụ đề trong vùng an toàn với preset đã chốt; tiêu đề tiếng Việt đủ dấu, đọc được ở 320 px. Mỗi cảnh có asset theo storyboard hoặc lặp có phê duyệt. | So frame nguồn/đầu ra, kiểm overlay của app phát mục tiêu và xem thumbnail 320 px. Xem chuyển cảnh, vùng tối, banding và vị trí chữ ở kích thước thực. |
| Biên tập và phát hành | Lời thoại, tên riêng, phụ đề, chapter và asset khớp bản đã duyệt; manifest đủ nguồn và người duyệt; người nghe hiểu câu chuyện và giữ được nhịp mong muốn. | Story Critic/Audio Pass theo playbook, nghe review liền mạch, QA toàn bộ upload pack và đối chiếu hash master. |
| Khả năng tái lập và phục hồi | Sau retry, artifact đã commit tiếp tục dùng được; thay input hoặc tham số cập nhật đúng stage; gián đoạn có thông báo và khôi phục. | Hai lượt cold/warm cho mỗi notebook trên phiên sạch, sau đó fault injection và so manifest/output. |

## Ma trận benchmark tiếp theo

| Workload | Nhánh và môi trường cần đo | Số đo cần ghi |
|---|---|---|
| NB01 30 s / 3 phút / 15 phút | Ngang và dọc, lời Hoa chuẩn/nhiễu, CPU và T4, có/không Demucs | CER transcript, số cue sai và drift P95, RTF từng ASR/TTS/mix/render, peak RSS/VRAM, CPU/compute GPU/encoder, tốc độ đọc/ghi. |
| NB02 10–12 phút, compilation 45–60 phút | Nhánh SDXL thật, ảnh cung cấp sẵn và CPU preview; hai lượt có/không loại một ảnh/chunk lỗi | RTF, latency/image, khung thiếu, độ sâu mute và chất lượng cảnh, peak RAM/VRAM, dung lượng scratch và tổng thời gian resume. |
| NB03 10 phút / 60 phút / 180 phút | A_wave/A_still, CPU/T4, source TXT và sách có nhiều chương/định dạng | TTS RTF/chương, stage RTF, peak RAM/VRAM, bitrate thực, dung lượng tạm, continuity và duration track cuối. |

Mỗi tổ hợp chạy ba lượt cold và ba lượt warm để lấy min/median/max cho pilot, mở rộng mẫu đủ lớn trước khi công bố p95. Tách thời gian cài/tải model, suy luận, tạo asset, mix, render và copy Drive. Giữ cùng fixture, preset, độ phân giải, encoder và điều kiện tải nền khi so sánh. Dùng `nvidia-smi` hoặc telemetry tương đương đo VRAM, compute và encoder trên máy có GPU. Hiện chưa có cơ sở công bố tốc độ phút/giờ của T4 hoặc cam kết `A_still` 2 giờ xuất trong 45 giây.
