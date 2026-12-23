# Chữ chuyển màu dọc trong CapCut Desktop

Dùng cho tiêu đề, giá và phần nhấn của phụ đề. MAORI V4 đã mở và xuất trên macOS ở 1080 × 1920, 30 fps, draft chính 200.0.0, draft con 199.0.0. Đã thử đổi chữ trong CapCut và hoàn tác trên bản thử. Cấu trúc này dùng hai lớp văn bản độc lập, không tự đồng bộ khi người dùng sửa.

## Dựng một lần

1. Lấy màu, phông chữ, cỡ, thời gian và vị trí từ manifest của video đang làm. Nếu có MP4 mẫu, ưu tiên màu và bố cục của mẫu đó. Dùng bảng MAORI khi khớp phong cách. Chữ đồng màu chỉ cần một lớp native.
2. Import [editable_gradient.py](../scripts/editable_gradient.py) từ thư mục scripts của skill trong adapter. Hàm đọc [mẫu cấu trúc đã bỏ nội dung dự án](../assets/gradient-pair.json), chỉ thêm dữ liệu vào draft staging trong bộ nhớ. Không phụ thuộc thư mục MAORI, không ghi registry, không mở ứng dụng. Đầu vào là material chữ CapCut mới có content JSON với styles, range UTF-16 và font đã liên kết. Tạo cặp **thay cho** việc thêm chính đoạn chữ đó vào timeline chính để tránh chữ chồng ba lần.
3. Dùng một cặp track cho các câu không trùng thời gian, một cặp riêng cho các câu chồng nhau. Một câu phụ đề có nhiều nhịp chỉ dùng một cặp clip ghép. Truyền từng nhịp với danh sách chỉ số style được tô, đánh số từ 0. Giữ nguyên màu các khoảng còn lại. Nếu từ nhấn chưa tách style, chia range trước. Không lấy toàn bộ màu từ text_color vì trường này có thể cũ.
4. Khi xuất, đồng bộ ID dự án và timeline mới trong Timelines/project.json, timeline_layout.json và cả draft_content.json lẫn draft_info.json ở gốc và Timelines/<ID>/ trên cấu trúc đã kiểm chứng. Dùng adapter tương thích với bản đích. Không thay stamp để ép mở. Kiểm tra đường dẫn thật của media, phông và mặt nạ. Không tạo file video giả cho clip ghép.

## Cách gọi trong adapter

Ví dụ đầu vào đã có draft staging, material chữ và keyframe từ dự án mới. Tọa độ tâm tính từ góc trái trên. Thời gian là microgiây, keyframe tính từ đầu clip. Tính thời lượng các nhịp từ hiệu hai mốc frame liên tiếp để tránh cộng dồn sai số.

```python
from editable_gradient import add_gradient, profile

pair = add_gradient(
    draft, [(duration_us, title_material, None)], start_us=start_us,
    x=cx, y=cy, name="Tiêu đề", palette="gold",
    settings=profile("impact", title_material["font_size"]),
    motion=common_keyframes, shadow_alpha=.6888,
)
# Với tiêu đề kế tiếp trên cùng hàng, truyền tracks=pair.
# Trong một câu có hai nhịp, mỗi material đã có các style tương ứng.
captions = add_gradient(
    draft, [(dt1, material1, [0]), (dt2, material2, [1])],
    start_us=caption_start_us, x=caption_x, y=caption_y, name="Phụ đề",
    palette="caption", settings=profile("caption", material1["font_size"]),
    shadow_alpha=.6888,
)
```

Hàm hỗ trợ draft 1080 × 1920 với render_index_track_mode_on bật, motion là common_keyframes ở clip ngoài. Kiểm tra schema trước khi dùng trên phiên bản khác. Với chuyển động hoặc hiệu ứng đặc thù, ánh xạ thêm bằng adapter. Không bỏ hiệu ứng cũ chỉ để dùng hàm này. Với màu riêng, truyền palette=(màu_chân, màu_đỉnh) dạng hai chuỗi RGB hex. Để giữ cỡ và tọa độ đã căn sẵn, đặt settings=dict(scale=1, dx=0, dy=0, feather=..., offset=...) với thông số mặt nạ tương ứng. Không nhân hệ số hai lần.

## Thông số đã dùng

| Kiểu | Màu chân | Màu đỉnh |
| --- | --- | --- |
| gold | #FFBD22 | #FFFFD7 |
| caption | #FFCC48 | #FFFFA3 |
| red | #DD1029 | #FFA79B |
| blue | #56B1FC | #D1F9FF |
| white ánh xanh | #EBF2FF | #FFFFFF |

Đây là RGB cuối trong styles[].fill.content.solid.color ở thang 0–1. Ghi nhất quán cả màu dự phòng. Với chữ có sẵn bóng theo kiểu MAORI, alpha của bóng trong rich text là 0,6888. Không nhân thêm hệ số màu hoặc bóng vào giá trị cuối.

Bảng dưới dùng r = cỡ chữ CapCut **trước khi căn** / 25,66645. Độ dịch dương đưa chữ xuống và đưa tâm chuyển màu lên theo hai cột riêng. Các giá trị là kinh nghiệm cho bộ phông và canvas này.

| Profile | Hệ số cỡ | Dịch xuống px | Feather | Tâm lên px |
| --- | ---: | ---: | ---: | ---: |
| hook · UTM Impact mở đầu | 0,913 | 7,6r | 0,290√r | 32r |
| impact · UTM Impact | 0,913 | 7,6r | 0,306√r | 34r |
| neusa · SVN-Neusa Bold | 0,907 | 4r | 0,310√r | 20r |
| price · Segoe UI Black | 0,901 | 3r | 0,288√r | 24r |
| caption · Segoe UI Bold | 0,905 | 5, sang trái 4 | 0,36 | 10 |
| old_price · Segoe UI Semibold | 0,905 | 4r | 0,30√r | 22r |

## Điều kiện để gradient hoạt động

- Dùng hai clip ghép trên hai track video kề nhau ở cùng cấp. Mỗi clip chứa timeline con có chữ native đặt tại tâm. Sao chép thời lượng, nội dung, font, cỡ, range, chuyển động và vị trí giống nhau. Gán ID riêng cho từng bản sao, bao gồm keyframe. Đặt transform và keyframe vị trí trên clip ngoài, tránh dịch hai lần. Mỗi segment trỏ đúng video đại diện, combination và các material phụ. Giữ draft con inline và để trống draft_file_path, draft_config_path, draft_cover_path. Tránh lồng nhiều cấp hoặc chia 4–16 lớp.
- Lớp dưới phủ toàn chữ, giữ bóng và viền. Lớp trên chỉ tô màu, bỏ shadows và strokes trong từng style, tắt bóng, viền và nền ở material để tránh viền kép. Lớp trên đặt common_mask ở clip ngoài, thêm ID mask vào extra_material_refs. Dùng Mirror “Cuộn phim” resource_id 7374021024985125377, width 1,5, height 0,5, centerX 0, centerY = 0,5 + offset / 960, rotation 0, invert false. Feather là số thập phân. Giá trị 0,0776 cho ranh giới gắt ở tiêu đề đầu và 5 trở lên làm chữ gần phẳng. Với bộ thông số đã khớp, không dò lại.
- Nếu đường dẫn mặc định không còn, tìm thư mục hiệu ứng Mirror đã cài của CapCut có config.json với name=mirror và thư mục amazingfeature. Truyền mirror=đường_dẫn_thật. Không dùng đường dẫn cache của máy khác hoặc gắn đường dẫn giả. Nếu canvas, phiên bản, kiểu gradient hay font khác đáng kể, giữ nguyên nguyên tắc hai lớp và điều chỉnh riêng thông số liên quan. Gradient nhiều hướng hoặc nhiều điểm màu có thể chỉ khớp gần đúng.

## Kiểm tra gọn

Kiểm tra cặp clip, ID, thời gian, màu, thứ tự, liên kết và các nhịp phụ đề bằng code. Không tạo lại dự án thử, quét nhiều mức feather hay render thêm chỉ để xác nhận kỹ thuật cũ. Khi đã có MP4 xuất từ CapCut, lấy khung ổn định ở tiêu đề đầu, tiêu đề giữa, phụ đề và giá hoặc CTA nếu có. So màu ở phần đặc bên trong nét chữ từ trên xuống, kiểm tra mép chữ và vị trí. Mốc của MAORI là 1,00 / 4,90 / 40,13 / 80,50 giây, mép chữ lệch tối đa 5 px ở bốn mẫu. Chọn mốc theo video mới. Nếu có lỗi, tập trung vào đoạn sai.

Khi giao, chỉ rõ cách sửa. Nhấp đúp từng clip ghép “nền chữ” và “màu trên”, chọn chữ trong timeline con và đổi cùng nội dung ở cả hai. Khi di chuyển hoặc cắt thời lượng, chọn cả cặp. Phụ đề nhấn từ cần sửa các nhịp liên quan.
