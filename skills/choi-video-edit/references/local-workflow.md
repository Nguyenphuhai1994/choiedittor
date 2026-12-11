# Tích hợp trên máy hiện tại

Tìm thư mục clone repo choiedittor và workspace video hiện tại trước khi dùng. Các đường dẫn work/outputs dưới đây là bố cục lịch sử, không được đóng gói trong repo.

- Workspace: `<video-workspace>`
- App: thư mục gốc repo `choiedittor`; Python: `.venv/bin/python` (bố cục lịch sử: `outputs/choi-edittor`, `work/code-video-env/bin/python`).
- Dịch vụ: `http://127.0.0.1:8765`, launcher `outputs/choi-edittor/Mo-Choi-Edittor.command`.
- `engine.py`: project CRUD, font, text validation, ASS/keyframe.
- `media_engine.py`: asset registry, track/clip, validate, compose, audio mix, trash.
- `import_project.py`: tạo dự án từ video và JSON chữ. **Chỉ dùng lệnh này chưa tạo timeline source nhiều clip**: init_timeline sẽ tạo một video nền và audio gốc. Muốn chỉnh từng cảnh/nhạc/SFX phải nạp mediaTracks từ manifest và register từng asset.

## Tạo dự án nhiều lớp bằng code

Đọc API hiện hành của engine/media_engine trước khi gọi; tránh tự tạo draft CapCut hoặc sửa registry theo phỏng đoán.

1. `E.create_project(clean_video, name)` tạo ID riêng và giữ đúng kích thước/fps.
2. `M.init_timeline(id)` khởi tạo cấu trúc, `M.register(id, source_path)` đăng ký media (copy khi cần tính di động).
3. Tạo `M.track(name, 'video' hoặc 'audio', clips)` và `M.clip(asset, start, source, duration)`; cập nhật volume/transform/transition bằng dict.update. Chỉ đặt mediaBaseline khớp bản clean khi clean thực sự được dựng từ đúng timeline này; không dùng baseline để bỏ qua một timeline chưa render.
4. Nhập text qua `E.import_text`, đặt `mediaTracks`, kiểm tra `E.validate`, `E.save_project`. Không dùng ID dự án đang chỉnh của người dùng cho video mới.
5. Dựng preview qua `/api/preview`, hoặc xuất `/api/export` với project/start/duration, theo dõi `/api/jobs/<id>`. Chỉ một job preview/export chạy cùng lúc.
6. Khi sửa media, Choi Edittor dùng nút “Cập nhật hình / âm thanh”; text xem trực tiếp bằng JASSUB/libass. Xuất luôn dùng timeline mới nhất.

## Giới hạn cần giữ đúng

- MP4 đã trộn tiếng không tự tách thoại/nhạc; MP4 có chữ dính không tự thành text layer.
- Dự án JSON chưa đóng gói media. Asset trỏ ra ổ ngoài phải đi cùng tài nguyên; đừng gọi là gói portable nếu chưa kiểm tra lại các đường dẫn.
- Track video phía dưới trong danh sách chồng lên track trước; audio có các track gốc/thoại, nhạc, SFX.
- Maori là ví dụ có cảnh đã căn khung/cache và source thoại riêng, không phải template nội dung cho mọi video.
- Xóa dự án qua thùng rác, có khôi phục; không dọn cache/source của dự án người dùng chỉ để tiết kiệm chỗ.
