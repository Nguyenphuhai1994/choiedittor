# Quy ước export CapCut

Thông tin dưới đây dựa trên MCP đang kết nối khi viết skill. Khám phá lại schema và khả năng trước khi dùng; không coi template CapCut 7.7 là cam kết hỗ trợ phiên bản đang cài.

## Công cụ và thứ tự phụ thuộc

- `get_status`, `get_paths`: kiểm tra app đang chạy và registry/draft root. Các lệnh tạo/ghi draft có thể yêu cầu app đóng.
- `create_draft`: tạo ID, nội dung, metadata và đăng ký dự án; sử dụng đường dẫn trả về, không đoán thư mục từ tên.
- `add_track`, `add_video`, `add_audio`, `add_text`, `add_subtitle`: dựng lớp/clip; lưu ID trả về trong mapping của manifest.
- `set_segment_transform`, `set_speed`, `set_volume`, `add_audio_fade`, `add_keyframe`: áp thuộc tính. Kiểm tra lại thời lượng sau set_speed.
- `resolve_effect` hoặc các lệnh list theo query hẹp: tìm đúng transition/animation/effect; không bịa resource_id hoặc tải toàn bộ danh mục vào context.
- `get_timeline_summary`, `get_project`, `validate_draft`: đối chiếu kết quả, kiểm tra path và lỗi cấu trúc.

Các lệnh ghi cùng draft có thể read-modify-write toàn file: chạy tuần tự, không Promise.all các mutation. Khi lỗi/timeout, đọc lại timeline và mapping trước retry. Không dùng force chỉ để bỏ qua bảo vệ.

## Những chỗ dễ sai

**Chữ chuyển màu dọc** — Áp dụng [gradient hai lớp chữ CapCut](editable-gradient.md) trước khi tạo track. Tái sử dụng cặp clip, màu và thông số tương ứng.

**Text/font:** add_text hiện công bố nội dung, size, màu, alignment và vị trí; không có trường font_path trong schema đã quan sát. Muốn giữ font chính xác phải dùng API khác đã xác minh hoặc adapter patch rich-text trên template đúng phiên bản, làm trên bản staging và validate. Không gửi tham số font không tồn tại. Range rich-text tính theo UTF-16, không dùng số ký tự Python trực tiếp với emoji/ký tự ngoài BMP. Kiểm tra dấu tiếng Việt và xuống dòng thực tế.

**Tọa độ/cỡ:** Choi Edittor dùng pixel canvas; CapCut/API có tọa độ tương đối tâm và keyframe position normalized. Không sao chép nguyên X/Y/size giữa hai hệ. Xác minh phép đổi trục, dấu Y, đơn vị và cỡ chữ bằng một clip test tại tâm/góc trước khi map toàn timeline. Không dùng một hệ số font của video cũ cho mọi font/kích thước.

**Thời gian:** MCP thường nhận giây, draft JSON thường có microsecond; đọc schema hiện hành. Keyframe tính từ đầu segment. Giữ source range và target range riêng. Có speed thì kiểm tra lại source consumed = target duration × speed cho tốc độ cố định.

**Transition:** add_transition gắn vào segment trước, ở mép cuối, giữa hai clip cùng track; mô tả công cụ cho biết CapCut overlap khi mở. Điều này khác cơ chế transition vào đầu clip không đổi timeline của Choi Edittor. Kiểm tra tổng thời lượng, handle nguồn, điểm thoại và keyframe sau khi áp; không cộng/trừ nửa duration theo phỏng đoán. Nếu cần thời gian cố định tuyệt đối mà native không đáp ứng, dựng bridge trên lớp riêng và ghi rõ là render sẵn.

**Audio:** nếu có track thoại tách riêng thì đặt volume video về 0. Không để original audio và extracted voice cùng phát. Ducking code có thể render thành stem nhạc riêng (volume vẫn sửa được, đường duck đã gộp), hoặc dùng volume keyframe native khi phù hợp; không gọi stem đã xử lý là ducking native.

**Alpha:** kiểm tra codec foreground có alpha trong CapCut thực tế. Không chấp nhận nền đen thay cho transparency. Giữ source người, foreground và nền riêng; phần matting đã render không đồng nghĩa có Auto Cutout native.

**Hiệu ứng tài nguyên:** ID hợp lệ chưa chứng minh effect đã tải, được cấp quyền hoặc dùng được khi offline. Không tự mua Pro/tài nguyên; nếu thiếu, dùng lựa chọn sẵn có phù hợp và báo phần khác mẫu.

## Đóng gói và schema

Ưu tiên MCP hiện có đủ chức năng. Nếu cần code patch, dùng template đúng phiên bản đã quan sát, ID mới, tham chiếu vật liệu/companion hợp lệ và ghi atomic; backup trước khi sửa. Không chỉnh tùy tiện stamp version để vượt kiểm tra. Có thể có draft_content.json, draft_info.json, metadata và cấu trúc Timelines khác nhau: phát hiện thay vì ghi đè hàng loạt các tên file đoán trước.

Đưa media cần thiết vào gói dự án khi API hỗ trợ copy_to_draft, kiểm tra font/effect/phụ thuộc riêng và rewrite path theo adapter. Giữ manifest đường dẫn gốc→bản sao để relink. Không chỉnh file đang được CapCut/cloud sync ghi.

Trong workspace `<video-workspace>` có `work/export-capcut.py`, `work/capcut-template.json` và draft cũ trong outputs. Đây chỉ là mẫu lịch sử: exporter có tên video, thư mục, version/font/effect hardcode và trạng thái application_tested=false. Không chạy như exporter chung hoặc coi đó là bằng chứng tương thích. Đọc phần cần thiết rồi tạo adapter theo phiên bản đích.
