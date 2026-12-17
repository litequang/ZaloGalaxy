# Giao việc cho Codex PC

Dán câu sau vào Codex khi đã mở thư mục dự án.

> Đọc AGENTS.md, PROJECT_MAP.md và docs/CODEX_PC.md. Chạy ZaloGalaxy trên Windows, kiểm tra ADB và tiếp tục các việc P0 trên điện thoại Android của tôi. Thử 1 màn hình rồi 3 màn hình trong đúng nhóm tôi mở. Kiểm tra mất kết nối và Quét tiếp. Chỉ dùng ảnh và tin thật cục bộ, không đưa lên Git. Báo rõ số ảnh lưu được từ tệp, số bản xem trước, mục thiếu ngày giờ và các trường hợp chưa ghép chắc chắn. Cập nhật map và test bằng dữ liệu giả lập.

## Chuẩn bị

1. Dùng git status và git fetch origin. Nếu chưa có repo, dùng git clone https://github.com/litequang/ZaloGalaxy.git. Không reset thay đổi đang có của người khác.
2. Chạy Start.cmd. Trong PowerShell, sau khi đã tạo .venv, chạy các lệnh sau ở thư mục gốc.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install playwright
.\.venv\Scripts\python.exe tests\browser_smoke.py
~~~

3. Dùng adb devices để biết kết nối, giữ số serial ở máy. Nếu adb chưa có, dùng bộ Platform-Tools chính thức được liên kết trong README. Không cần khởi động lại máy, root, đăng xuất hoặc dọn Zalo.
4. Chỉ thao tác trên đúng nhóm mà chủ máy mở. Xác định tiêu đề thật trên điện thoại và nhập ở giao diện cục bộ. Không đưa tên nhóm vào mã nguồn. Dùng thử một phiên mới ở đoạn có tin trước hoặc sau ảnh.

## Hiệu chỉnh và xác minh

- Nếu giao diện không được nhận diện, chẩn đoán cục bộ loại node và resource-id trong android.parse. Tránh in text, content-desc, số máy và ảnh vào log hoặc prompt. Không bỏ lớp kiểm tra nhóm để làm cho test chạy. Nếu không thể nhận diện chính xác thì giữ chế độ nhập tay.
- Nếu chỉ có một ảnh lớn của toàn màn hình, kiểm tra Zalo có cung cấp bounds cho ảnh con không. Với node gộp, giữ nguồn và đề xuất phương án cắt theo vùng có thể điều chỉnh. Không đoán nội dung hay dùng đồng hồ hệ thống thay giờ gửi. Nếu ngày/giờ nằm ở phần chi tiết, xác minh đường thao tác thực tế với chủ máy.
- Xác nhận cách Lưu về máy bằng giao diện Zalo trên một ảnh được chọn. So kích thước tệp và độ nét với ảnh mở lớn. Chỉ nhập tệp do người dùng chọn hoặc do thao tác vừa xác nhận tạo ra. Không liệt kê toàn bộ thư viện máy để dò khách. Lưu liên kết về nguồn, kiểm tra album đủ hai màu.
- Thử ba màn hình có chồng lấp. Kiểm tra thẻ ảnh, nội dung trước/sau, @tag, người gửi, giờ, ngày và đoạn hội thoại. Ghi lại chỉ số tổng hợp, không ghi dữ liệu riêng tư.
- Ngắt cáp sau một mốc đã lưu. Mở lại ứng dụng, nối thiết bị, chọn đúng phiên rồi Quét tiếp. Kiểm tra mốc tăng khi có màn hình mới. Lặp lại khi ngắt sau cuộn, trước ghi. Nếu vị trí đã đổi quá xa phải dừng, không nhảy mốc.
- So sánh trên một ngày đã biết số lệnh. Báo số lệnh đúng, sai, thiếu, trùng, chưa rõ thời gian, số tệp ảnh và số ảnh chỉ có bản xem trước. Nếu chưa có điện thoại thì ghi rõ phần nào chưa thử. Chỉ mở rộng sau khi biết sai số.

## Khi bàn giao

Tách commit theo phạm vi, cập nhật test giả lập và PROJECT_MAP.md, kiểm tra git diff --cached. Chỉ đưa mã và tài liệu sạch lên GitHub. Không công bố dữ liệu thực, kể cả trên issue hoặc ảnh demo.
