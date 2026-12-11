# Choi Edittor

Trình chỉnh sửa video cục bộ với timeline video, chữ, phụ đề và âm thanh; kèm hai skill dựng video bằng code cho Codex.

## Chức năng

- Chọn nhiều lớp chữ để đổi font, cỡ và thuộc tính đồng loạt.
- Keyframe vị trí, cỡ, xoay và độ hiện của chữ; hiệu ứng vào.
- Nhiều lớp video, cắt/tách/nhân bản, tốc độ, transform và chuyển cảnh.
- Track âm thanh gốc/thoại, nhạc, SFX; âm lượng, fade và tắt/bật track.
- Nhiều dự án; xóa vào thùng rác và khôi phục.
- Xem trước chữ bằng JASSUB/libass; xuất MP4 bằng FFmpeg.

## Cài đặt trên macOS

Cần Python 3.10–3.12, Node.js 18+ và FFmpeg có bộ lọc `ass`/libass. Mã được phát triển trên macOS; Windows/Linux chưa được kiểm tra đầy đủ.

```sh
brew install ffmpeg
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci
npm run build
.venv/bin/python launch.py
```

Sau khi cài xong có thể nhấp đúp `Mo-Choi-Edittor.command`. App chỉ lắng nghe tại `127.0.0.1:8765`; không triển khai trực tiếp lên máy chủ công khai.

Lần đầu app tìm font Arial/DejaVu trên hệ thống và dùng cho ba kiểu chữ mặc định. Nếu máy không có, chỉ định một font TTF/OTF hợp lệ trước khi chạy:

```sh
export CHOI_DEFAULT_FONT="/duong/dan/font.ttf"
.venv/bin/python launch.py
```

Để tìm thêm font trong tài nguyên của bạn, đặt `CHOI_FONT_LIBRARY` tới thư mục chứa font. Các biến được mô tả trong `.env.example`; app không tự đọc file `.env`.

## Sử dụng

1. Bấm logo/tên dự án → **Tạo từ video mới** để nhập MP4/MOV/M4V/WebM.
2. Thêm chữ hoặc nạp JSON lớp chữ. Đánh dấu các lớp để sửa hàng loạt; dùng bảng keyframe cho một lớp.
3. Chọn clip video/âm thanh trên timeline để sửa; dùng **+ Video / âm thanh** để nạp thêm nguồn.
4. Sau khi sửa media, bấm **Cập nhật hình / âm thanh** để dựng preview. Chữ cập nhật trực tiếp.
5. **Xuất MP4** xuất toàn bộ hoặc tối đa 5 giây từ playhead. Kết quả nằm trong `exports/`.

Thay đổi tự lưu trong `data/projects/<id>/`, tối đa 20 bản dự phòng. Dự án xóa được chuyển vào `data/trash/`.

### Nạp bản dựng bằng code

```sh
.venv/bin/python import_project.py --video clean.mp4 --layers layers.json --name "Video mới"
```

`layers.json` tối thiểu:

```json
{"layers":[{"text":"Tiêu đề","start":0,"end":3,"x":540,"y":960,"size":140,"fontId":"headline","color":"#FFFFFF"}]}
```

Lệnh trên tạo dự án từ một video nền và các lớp chữ. Muốn chỉnh từng cảnh và từng nguồn nhạc/SFX, cần tạo `mediaTracks` với `engine.py` và `media_engine.py`; xem hướng dẫn trong skill. MP4 đã gộp nhạc/thoại hoặc dính chữ không tự tách thành các lớp nguồn.

## Hai skill Codex

- [`choi-video-edit`](skills/choi-video-edit/SKILL.md): dựng bằng code, xuất MP4 và giữ lớp chỉnh sửa trong Choi Edittor.
- [`choi-code-to-capcut`](skills/choi-code-to-capcut/SKILL.md): dựng bằng code và bàn giao dự án CapCut Desktop nhiều lớp.

Sao chép từng thư mục skill vào `$CODEX_HOME/skills` hoặc `~/.codex/skills`, rồi mở phiên Codex có skill đã được nhận diện. Ví dụ:

> Dùng $choi-code-to-capcut dựng video từ source […], theo kịch bản […] và Style […]. Bàn giao dự án CapCut có các lớp chỉnh sửa được.

Skill CapCut là quy trình dành cho agent; không phải nút xuất CapCut tích hợp sẵn trong app. Cần MCP/adapter CapCut tương thích và kiểm tra trên phiên bản đích.

## Kiểm tra

```sh
.venv/bin/python tests/smoke.py
```

Bài kiểm tra tạo video tổng hợp trong thư mục tạm, kiểm tra thư viện trống, font mặc định, nhập video, keyframe, chuyển cảnh, xuất âm thanh và xóa/khôi phục; không đọc dự án cá nhân.

## Phạm vi bản mã nguồn

Repo không chứa video khách hàng, dự án Maori, font thương mại, bản xuất, model, cache hay môi trường Python/Node đã cài. App khởi động với thư viện trống; người dùng cung cấp media/font của mình. Các nhánh hỗ trợ dữ liệu Maori cũ chỉ hoạt động khi có đầy đủ workspace legacy được chỉ định; không cần chúng cho dự án mới.

Logo Choi Agency được cung cấp trong quá trình xây dựng app. Xem [`THIRD-PARTY-NOTICES.txt`](THIRD-PARTY-NOTICES.txt) cho các thông báo thư viện liên quan. Repo không cấp thêm quyền sử dụng logo, font hoặc tài nguyên của bên thứ ba.
