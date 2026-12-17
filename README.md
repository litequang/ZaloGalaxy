# ZaloGalaxy · Kho lệnh in

Ứng dụng tra cứu cục bộ cho một nhóm sản xuất. Chọn ngày để xem lưới ảnh, gõ từ khóa không dấu hoặc mở đoạn hội thoại quanh ảnh. Có thể dùng kho khi đã rút cáp.

**Bản thử nghiệm.** Kho dùng được với ảnh nhập từ máy. Trình quét Android đọc phần giao diện mà máy cho phép, lưu ảnh màn hình và đề xuất bản nháp. Chưa xác minh trên Zalo thật, chưa tự tải tệp ảnh gốc và chưa đủ căn cứ để quét cả năm không giám sát.

[Bản đồ dự án](PROJECT_MAP.md) · [Giao việc cho Codex PC](docs/CODEX_PC.md) · [Quy ước cho AI](AGENTS.md)

## Chạy trên Windows

1. Tải ZIP bằng nút Code của GitHub và giải nén, hoặc clone kho. Cài Python 3.11 hoặc 3.12 cùng pip từ [python.org](https://www.python.org/downloads/windows/).
2. Mở Start.cmd. Lần đầu cần Internet để cài Pillow vào .venv. Cửa sổ trình duyệt mở trên 127.0.0.1 với cổng ngẫu nhiên. Giữ cửa sổ lệnh mở, nhấn Ctrl+C để tắt sau khi đã dừng quét.
3. Chọn **Nhập ảnh → Thêm ảnh**. Chọn một hoặc nhiều ảnh của cùng lệnh, nhập ngày giờ gửi và nội dung rồi lưu. Chọn ngày đầu để xem riêng ngày đó. Đổi ngày cuối để mở rộng khoảng tìm kiếm.
4. Bấm thẻ ảnh để phóng to, chép ảnh, tải tệp hoặc sửa. Dùng ← → để xem ảnh tiếp theo. Gỡ ảnh chỉ thay đổi liên kết khi lưu lệnh, không xóa dữ liệu nguồn.

## Thử Android và quét tiếp

1. Tải [Android SDK Platform-Tools cho Windows](https://developer.android.com/tools/releases/platform-tools), đặt thư mục platform-tools chứa adb.exe cạnh Start.cmd hoặc thêm vào PATH. Bật [gỡ lỗi USB](https://developer.android.com/tools/adb#Enabling) trên điện thoại. Chỉ cấp quyền cho máy tính cá nhân tin cậy. Tắt gỡ lỗi sau khi dùng.
2. Mở đúng nhóm trên Android, dọc toàn màn hình. Đóng bàn phím, ẩn thông báo nổi và giữ nguyên tỷ lệ chữ, màn hình, giao diện sáng/tối. Chọn đoạn cần thử. Tên nhóm phải phân biệt được với các nhóm khác.
3. Bấm **Quét từ Android**, chọn **Phiên mới**, nhập đúng tên hiển thị. Chọn **1 màn hình** rồi bắt đầu. Ứng dụng chụp vị trí hiện tại. Không chạm máy trong khi chạy. Mở bản nháp và **Xem hội thoại** để đối chiếu. Nếu tên nhóm hoặc ô chat không đọc được, công cụ sẽ dừng.
4. Khi đã kiểm tra đúng nhóm và thấy nội dung, chọn **3 màn hình → Quét tiếp**. Máy cuộn về tin cũ. Mỗi lượt có giới hạn. **Tạm dừng** chờ thao tác hiện tại xong. Giữ tab mở khi đang quét.
5. Nếu rút cáp, đóng trình duyệt hoặc mất điện, mở lại ứng dụng, nối điện thoại, mở **Phiên quét**, chọn đúng số phiên rồi **Quét tiếp**. Khi còn đúng mốc, trình quét thử cuộn một lần. Nếu máy đã cuộn trước khi mất cáp, công cụ thử nhận diện phần chồng lấp và lưu ngay màn hình đó. Nếu khác quá xa, bấm ảnh mốc để phóng to và tự cuộn Zalo về gần vị trí cũ. Không tạo phiên mới để nối phiên cũ.
6. Xem **Cần kiểm tra** để tìm mục thiếu ngày giờ hoặc có thể ghép nhầm. Đối chiếu tin phía trước và sau, sửa nội dung, thêm tệp thiết kế nếu có. Bỏ chọn ô cần kiểm tra rồi lưu. Nếu không xác định được ngày, giữ nháp.

Nếu thiết bị không đọc được qua /dev/tty, trình quét dùng tệp XML tạm tên ngẫu nhiên zg-… trong /data/local/tmp của ADB rồi xóa đúng tệp vừa tạo. Khi mất cáp đột ngột tệp tạm này có thể còn trên thiết bị.

Mốc đo theo màn hình, không phải số lệnh. Một màn hình có thể xuất hiện ở nhiều vị trí cuộn. Các bản nháp có thể trùng hoặc thiếu ảnh. Khi không tách được ảnh, cả màn hình được lưu thành một nháp. Bộ lọc ngày không hiện mục chưa rõ ngày. Chưa hỗ trợ tự nhảy đến ngày trong Zalo.

## Lưu trữ

- Trên Windows, dữ liệu nằm ở %LOCALAPPDATA%\ZaloGalaxy gồm archive.sqlite, media và thumb. Dùng biến ZALAGALAXY_HOME nếu cần ổ khác. Chọn thư mục riêng nằm ngoài Git và ngoài thư mục đồng bộ đám mây.
- Muốn sao lưu, dừng quét, tắt ứng dụng và chép nguyên thư mục dữ liệu sang ổ riêng. Muốn phục hồi, trỏ ZALAGALAXY_HOME tới bản sao khi mở ứng dụng. Không ghi đè bản cũ khi chưa kiểm tra.
- Dữ liệu lưu trên đĩa không có mã hóa riêng. Giữ máy và bản sao lưu trong tài khoản Windows có quyền truy cập phù hợp. Ảnh chụp có thể chứa thông tin riêng tư của thành viên. Không chia sẻ URL cục bộ, dữ liệu hay log lên repo công khai.
