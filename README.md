# TSMZ Video Converter PC — 0.4.5

© Copyright by The Superior Mind-Zone.

Copyright applies to the original TSMZ application code, interface, and documentation. Third-party components remain the property of their respective owners.

Ứng dụng HTML chạy cục bộ trên PC, gồm hai luồng xử lý hoàn chỉnh trong cùng giao diện: nén H.265/HEVC và AI Upscale trước khi mã hóa H.265. Không tải video lên cloud.

Bản đóng gói đầy đủ 0.4.5 bao gồm toàn bộ mã nguồn ứng dụng, bộ cài, engine launcher, tài liệu và kiểm tra. ZIP không chỉ là hotfix. Giải nén nguyên thư mục `TSMZ-Video-Converter-PC`, chạy `install-all.bat` lần đầu; các lần sau chạy `start-windows.bat`. File khởi động có thể dò thư mục ứng dụng bên dưới thư mục chứa nó, miễn là tìm thấy `server.py` và `index.html` cùng một thư mục.

## Tải bản PC v0.4.5

[TSMZ-Video-Converter-PC-v0.4.5-Full.zip](downloads/TSMZ-Video-Converter-PC-v0.4.5-Full.zip)

Mã nguồn HTML và backend nằm ngay thư mục gốc của repository này.

## Chức năng

### 1. H.265 / HEVC Converter
- Chuyển mã các định dạng video đầu vào được hỗ trợ sang MKV/H.265 bằng FFmpeg + libx265.
- Giữ nguyên kích thước và tốc độ khung hình nguồn; không tự ý đổi FPS.
- Cho phép chọn preset, CRF và Lossless.
- Sao chép âm thanh, phụ đề và attachment tương thích; hỗ trợ giữ font đính kèm của phụ đề ASS/SSA trong MKV. Giữ metadata và chapter khi container cho phép.
- Giữ mọi video track chính, thay vì chỉ lấy track đầu tiên.
- Hậu kiểm số lượng video/audio/subtitle/attachment, codec HEVC và độ phân giải trước khi đánh dấu hoàn tất.

### 2. AI Upscale + H.265
- Tách frame, xử lý bằng Real-ESRGAN NCNN/Vulkan trên PC, sau đó ghép lại thành MKV/H.265.
- Chọn scale đầu ra 2x / 3x / 4x, model, GPU tile, preset, CRF hoặc Lossless. Ba model x4 được inference ở native 4x rồi dùng Lanczos để resize khi chọn đầu ra 2x/3x. AnimeVideo-v3 dùng đúng model native `x2`, `x3` hoặc `x4` theo scale đã chọn.
- Có tiến độ theo từng giai đoạn, tiến độ inference theo số frame, thời gian chạy và khả năng hủy tác vụ.
- Giữ audio, subtitle, attachment, metadata và chapter tương thích; từ chối file có nhiều video track chính thay vì âm thầm bỏ góc máy.
- Hậu kiểm HEVC, kích thước, thông tin màu và số lượng luồng phụ trước khi xuất file cuối.
- Tự áp dụng góc xoay hiển thị khi giải mã frame và xóa metadata xoay cũ trước khi ghép lại để tránh phát xoay hai lần.

## Cài đặt trên Windows

Chạy `install-all.bat`. WinGet và Microsoft Store không còn là điều kiện bắt buộc. Khi máy thiếu thành phần, bộ cài tải trực tiếp từ nguồn chính thức:

1. Python 3.13.17 Windows installer từ Python.org; cài theo user hiện tại, không cần quyền Administrator.
2. FFmpeg essentials ZIP từ Gyan.dev; gói có FFmpeg, FFprobe và libx265. Cài portable trong `tools/ffmpeg`, không cần cài vào Windows PATH toàn hệ thống.
3. Real-ESRGAN NCNN/Vulkan portable cùng sáu model (12 file `.param`/`.bin`), gồm AnimeVideo-v3 x2/x3/x4.
4. Chạy bộ test PC; chỉ khi test pass mới tự khởi động ứng dụng.

Các thành phần đã có và vượt qua kiểm tra sẽ được bỏ qua. Python và FFmpeg được thêm vào PATH của tiến trình installer/runner; không dùng `setx` để ghi đè PATH hệ thống. Các file tải xuống có timeout và retry. Bộ cài AI hiển thị tiến độ tải bằng curl, thời hạn tải 30 phút, xác minh từng model và giữ bản cài trước nếu thay thế thất bại.

Nếu chỉ cài riêng engine AI, chạy `install-ai-upscaler.bat`. Để mở ứng dụng sau cài đặt, dùng `start-windows.bat`. Giao diện mở tại `http://127.0.0.1:8765`.

## Model và giới hạn xử lý AI

- **Real-ESRGAN x4plus:** model tổng quát, lựa chọn khởi đầu cho phim live-action.
- **Real-ESRNet x4plus:** model tổng quát ít thiên về tăng cường chi tiết hơn.
- **Real-ESRGAN x4plus-anime** và **AnimeVideo-v3:** lựa chọn cho nội dung anime.
- **GPU Tile:** Auto mặc định; nếu thiếu VRAM có thể thử 128, 64 hoặc 32.
- Hệ thống hiện nhận nguồn SDR 8-bit. Từ chối HDR PQ/HLG, pixel format 9-bit trở lên, video có alpha, VFR có dấu hiệu rõ và file có nhiều video track chính. Không tự hạ bit-depth, tone-map hoặc đổi timestamp khi chưa có pipeline bảo toàn tương ứng.
- Giữ thông tin color range/space/primaries/transfer đã biết và kiểm tra lại sau mã hóa. Giữ chroma 4:2:2/4:4:4 khi nguồn được nhận diện.
- Real-ESRGAN là mô hình xử lý từng frame, không dùng ngữ cảnh thời gian của video. Có thể xuất hiện flicker, chi tiết thay đổi giữa frame hoặc đường nối ở biên tile. AI tạo chi tiết có vẻ hợp lý, không khôi phục chắc chắn chi tiết gốc chưa từng được ghi lại.
- Frame PNG trung gian cần dung lượng ổ đĩa tạm lớn, đặc biệt với video độ phân giải cao hoặc dài.
- Artwork dạng attached-picture/cover được nhúng như video stream không được giữ trong luồng MKV hiện tại. Attachment riêng như font vẫn được giữ khi tương thích.

## Thư mục

- `install-all.bat` — kiểm tra, cài các thành phần còn thiếu, chạy test và mở ứng dụng.
- `index.html` — giao diện HTML.
- `server.py` — API cục bộ, upload, quản lý tác vụ, tiến độ và hủy.
- `upscale_video.py` — pipeline Real-ESRGAN + H.265.
- `install-ai-upscaler.ps1` / `.bat` — bộ cài engine AI.
- `work/` — file upload và dữ liệu tạm.
- `output/` — video MKV hoàn tất.
- `logs/` — log chẩn đoán được giữ lại khi tác vụ thất bại; mở trực tiếp bằng nút trong giao diện.

## Kiểm tra và trạng thái

Bộ tính năng xử lý H.265 và AI Upscale đã được tích hợp trong bản PC 0.4.0. Bộ kiểm tra gồm 30 kiểm tra backend, 5 kiểm tra giao diện và 6 kiểm tra hợp đồng của bộ cài all-in-one (41 kiểm tra). Bài tích hợp FFmpeg tạo MKV có video, audio, SRT và attachment rồi gọi chính worker chuyển mã và hậu kiểm đầu ra.

Chạy `run-tests-windows.bat` hoặc tại thư mục này chạy `python -m unittest discover -s tests -v`. Workflow GitHub Actions chạy test trên Ubuntu và Windows; job Windows cài FFmpeg để thực thi bài tích hợp H.265 thay vì bỏ qua.

Các điểm cần xác nhận bằng máy PC đích vẫn gồm: cài đặt Windows thực tế, Vulkan khởi tạo trên GPU, inference các model, độ ổn định với video dài, kiểm tra phát lại và hiệu năng. Đây là các phép xác minh phụ thuộc driver/phần cứng và file nguồn; không thể kết luận chỉ từ kiểm tra mã nguồn hoặc CI không có GPU.
