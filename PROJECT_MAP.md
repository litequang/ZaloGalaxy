# ZaloGalaxy · Bản đồ cho người phát triển và AI

**Trạng thái v0.1** · Kho ảnh cục bộ chạy bằng Python + SQLite + trình duyệt. Có kết nối ADB thử nghiệm và mốc phục hồi. Chưa kiểm chứng trên Zalo Android thật. Không coi bản nháp là lệnh đã xác nhận.

Bắt đầu từ [AGENTS.md](AGENTS.md), [README.md](README.md) và [nhiệm vụ máy Windows](docs/CODEX_PC.md). Chỉ có một repo nguồn. Máy Windows giữ dữ liệu riêng.

## Nhu cầu và tiêu chí

1. Một nhóm ra lệnh in, lịch sử trên Android hơn một năm. Người dùng thường chỉ nhớ ngày. Ưu tiên lọc nhanh bằng ngày gửi ảnh và hiển thị thumbnail nhiều cột.
2. Đơn vị nghiệp vụ là lệnh. Một ảnh ghép nhiều thiết kế vẫn có thể là một lệnh. Hai ảnh hai màu có thể nằm trong cùng album. Tin hướng dẫn có thể đứng trước, sau hoặc dính vào ảnh. Người được @tag có thể là thợ, không suy diễn đó là người gửi.
3. Mất cáp hoặc đóng app không được làm mất tiến độ đã ghi. Khi vị trí thay đổi ngoài phạm vi đối chiếu, dừng và cho người vận hành xem mốc. Không khẳng định đủ dữ liệu nếu chưa đo.
4. Không đồng bộ dữ liệu khách lên GitHub. Chưa có yêu cầu Firebase, LAN, OCR, phân quyền hay tích hợp trực tiếp vào phần mềm sản xuất.

## Tệp và trách nhiệm

| Điểm vào | Trách nhiệm | Khi nào sửa |
|---|---|---|
| Start.cmd, requirements.txt | Môi trường Python Windows, Pillow | Cài đặt và khởi chạy |
| app.py | HTTP trên 127.0.0.1, token phiên ngẫu nhiên, kiểm tra Origin, khóa ADB trong tiến trình | API hoặc bảo vệ cục bộ |
| android.py · Phone, parse | ADB, xác minh đúng tiêu đề nhóm và ô chat, lọc node, chụp và cuộn | Khác biệt phiên bản Android hoặc Zalo |
| android.py · propose | Gom ImageView cùng hàng và tìm chữ lân cận | Chú thích, album, ngày giờ |
| android.py · alignment | So ảnh xám trong vùng hội thoại, thử dịch dọc về tin cũ | Khôi phục sau cuộn |
| archive.py · store, save, query | SHA-256, thumbnail, phiên bản khi sửa, tìm kiếm không dấu, 48 mục mỗi trang | Lưu và tra cứu |
| archive.py · scan, context | Transaction của một màn hình, mốc cuối, ngữ cảnh ba màn hình | Lỗi, nối phiên, chống trùng |
| web/index.html, style.css, app.js | Bộ lọc, thư viện, trình xem và sửa, vòng quét từng bước | UX |
| tests/test_archive.py, test_http.py | Kiểm thử tổng hợp, ngắt kết nối, ghi lỗi, HTTP | Hồi quy |
| tests/browser_smoke.py, .github/workflows/check.yml | Playwright + Edge trên Windows, không dùng điện thoại | Kiểm thử giao diện |

## Luồng và hợp đồng dữ liệu

- GET list nhận start, end (YYYY-MM-DD), q, run, draft, skip. Các ngày thiếu được lưu bằng chuỗi rỗng. Lọc theo ngày không trả về ngày chưa biết. GET context?frame=N trả mốc được chọn cùng hai mốc kề trong chính phiên đó.
- POST upload nhận byte tệp do người dùng chọn, trả name và kind=file. POST save nhận day, at (HH:MM), sender, note, images, draft. Khi sửa phải gửi id và version để chống ghi đè. Nguồn ảnh gồm file do người dùng chọn, crop cắt từ màn hình hoặc screen chụp hội thoại.
- POST run tạo runs(id,title,last,created). POST step lấy đúng một màn hình. Trình duyệt gọi nối tiếp trong lượt có giới hạn. Tạm dừng chặn bước kế, không hủy transaction đang chạy.
- frames(id,run,photo,nodes) là nguồn ảnh và node theo thứ tự giao diện, không phải toàn bộ DB của Zalo. orders(frame,day,at,sender,note,images,draft,terms,version) là bản ghi có thể chỉnh. Không sửa nguồn theo bản ghi. Chỉ mục ngày phục vụ lọc, terms được tìm bằng instr sau khi bỏ dấu.
- media và thumb lưu theo SHA-256. Ghi tệp tạm và đổi tên trước khi commit SQLite. Có thể còn tệp rời nếu ứng dụng bị ngắt khi ghi. Không tự xóa tệp. Mốc last, khung hình và bản nháp cùng transaction. Thao tác trên điện thoại nằm ngoài transaction.

## Phục hồi

| Trạng thái quan sát được | Hành động |
|---|---|
| Phiên chưa có last | Ghi màn hình đang mở |
| Khớp last | Thử cuộn một bước về trước rồi cần thấy phần chồng lấp |
| Đã cuộn trước lúc mất cáp | Ghi màn hình đang thấy nếu khớp phần chồng lấp, không cuộn thêm |
| Mất kết nối, nhóm lạ, sai hướng, hết lịch sử, không khớp hoặc lỗi ghi | Dừng, giữ last. Người dùng chọn lại phiên và đối chiếu ảnh mốc |

Giới hạn hiện tại là so hình gần đúng, có thể sai với mẫu lặp lại, đổi tỷ lệ hoặc ảnh đang tải. Chống trùng chính xác cùng ảnh màn hình trong một phiên. Nhiều khung nhìn khác nhau vẫn có thể tạo bản nháp trùng. Phiên không tự tìm lại một ngày sau khi Zalo nhảy xa. Chỉ chạy một phiên bản ứng dụng với một điện thoại tại một thời điểm.

## Hàng đợi công việc

- **P0 · Codex PC** Kiểm thử một màn hình thật, hiệu chỉnh bộ nhận diện tên nhóm, ô chat, ngày giờ, loại ảnh và album trên thiết bị. Dùng dữ liệu giả lập cho kiểm thử repo.
- **P0 · Chất lượng ảnh** Kiểm chứng thao tác lưu ảnh từ giao diện Zalo và gắn đúng tệp người dùng đã lưu với đúng ảnh nguồn. Phải có đối chiếu thực tế trước khi tự động hóa. Không ghi đè ảnh chụp, không gọi ảnh thu nhỏ là ảnh gốc.
- **P1 · Độ đầy đủ** Theo dõi mốc ngày qua nhiều màn hình và tin chồng lấp, thử hai người gửi xen kẽ, qua nửa đêm và cùng mẫu nhiều lần. Thêm cách ghép/tách bản nháp, đánh dấu trùng có hoàn tác.
- **P1 · Phục hồi thực địa** Thử rút cáp và khởi động lại, so thứ tự với lượt quét liền mạch. Đo thiếu, trùng và tỷ lệ ghép sai trên một ngày thật trước khi nâng giới hạn.
- **P2** Sau khi dữ liệu ổn định mới cân nhắc đóng gói .exe và tối ưu kho lớn. Không ghi dữ liệu thật vào bộ cài.

Sau từng thay đổi cập nhật trạng thái, tệp phụ trách, lỗi còn lại và bước kiểm chứng tiếp theo tại đây.

## Nhật ký Windows · 17/12/2026

- Giai đoạn 1: clone kho vào máy Windows, đọc đủ bốn tài liệu, fetch và xác nhận nhánh main sạch. Tạo `.venv` bằng Python 3.14, cài Pillow và Playwright; Node.js 22 và Edge hoạt động. Cài Platform-Tools chính thức trong thư mục được Git bỏ qua.
- Chạy ứng dụng trên 127.0.0.1, dữ liệu ở `%LOCALAPPDATA%\ZaloGalaxy` ngoài repo. Kiểm thử nền: 9 unittest đạt, `node --check web/app.js` đạt, Edge browser smoke đạt.
- ADB chưa thấy thiết bị tại thời điểm kiểm tra. Chưa đọc hội thoại, chưa lấy ảnh thật, chưa kiểm chứng lưu ảnh Zalo hay rút cáp thực tế. Tiếp theo: cải thiện giữ ngữ cảnh/album và chống trùng bằng fixture giả lập, sau đó thử 1 rồi 3 màn hình khi điện thoại sẵn sàng. Chưa cho phép suy diễn đã đủ điều kiện quét cả năm.
