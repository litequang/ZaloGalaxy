# ZaloGalaxy · Kho lệnh in

**Bản đang làm trên nhánh `wip/conversation-bulk-dates`: chưa sẵn sàng quét cả năm.** Đã dừng ứng dụng để chủ máy tắt máy. Phiên lướt ảnh cũ giữ mốc 6 vị trí; chế độ hội thoại mới chưa hoàn tất thử 3 màn hình trên điện thoại. Xem bàn giao cuối PROJECT_MAP.md trước khi tiếp tục.

Ứng dụng tra cứu cục bộ cho một nhóm sản xuất. Chọn ngày để xem lưới ảnh, gõ từ khóa không dấu hoặc mở đoạn hội thoại quanh ảnh. Có thể dùng kho khi đã rút cáp.

**Bản thử nghiệm trên Windows.** Trình quét đã lấy được tệp ảnh bằng giao diện Zalo thật: mở ảnh, yêu cầu HD nếu có, bấm Lưu rồi đọc đúng tệp mới qua ADB. Không gọi tệp này là ảnh gốc của người gửi khi chưa có căn cứ. Ảnh chụp chỉ dùng làm mốc và đối chiếu nguồn; nút quét không dùng ảnh chụp thay tệp thiết kế. Chưa đủ điều kiện quét cả năm: còn cần nối các đoạn lịch sử, kiểm chứng phục hồi thực tế và ngày đầy đủ.

**Lấy ảnh trước, ghép tin chữ sau:** mở đúng hội thoại trên điện thoại, vào **Quét từ Android → Lấy ảnh + thời gian + chú thích → Đọc điểm bắt đầu**, chọn tin ảnh rồi lấy lượt 1/3/10 ảnh. Ứng dụng mở từ hội thoại và lướt về ảnh cũ, lưu riêng từng tệp cùng giờ, người gửi và chú thích nếu có; không cần đếm album. Ảnh không có chữ vẫn được lưu để ghép tin rời sau. Nhãn thời gian Zalo được giữ nguyên và hiện trong chi tiết; nếu chỉ có thứ trong tuần thì ngày đầy đủ để trống. Khi lỗi, bấm lại cùng lượt hoặc đọc danh sách lượt dở để tiếp tục. Không thay đổi mốc quét màn hình cũ.

Đã thử trên điện thoại thật 3 tệp liên tiếp, giữ giờ và chú thích; thử lại cùng lượt không tạo thêm bản ghi.

**Lấy liên tục:** sau khi đọc/chọn điểm bắt đầu, bấm **Lấy liên tục về ảnh cũ**. Ứng dụng chạy nền, ghi mốc sau mỗi ảnh và cập nhật bộ đếm. **Tạm dừng lấy ảnh** chờ ảnh hiện tại xong rồi dừng. Đóng tab vẫn chạy; giữ ứng dụng Python và cáp USB. Sau lỗi hoặc khởi động lại, đọc điểm bắt đầu rồi chọn phiên dở để nối cùng mã. Giữ điện thoại tại ảnh đang neo. Đến đầu tập ảnh Zalo đang nạp sẽ dừng và báo rõ; chưa tự nối mọi đoạn chưa nạp, chưa xác nhận lấy hết cả năm. Tin chữ gửi rời chưa có chức năng lấy riêng/ghép tự động.

Đã thử thành công một mẫu 2 ảnh: lấy đủ hai tệp, giữ thứ tự, ngày giờ và tin nhắn liên quan. Với tin nhiều ảnh, mở **Quét từ Android → Thử lấy một tin nhiều ảnh → Đọc tin ảnh đang thấy**, chọn tin và xác nhận số ảnh rồi lấy. Ứng dụng đọc chỉ số trang thật qua sự kiện Android; số trang của cả thư viện không phải số ảnh trong album. Mẫu đang lấy dở có thể tiếp tục cùng lượt, không thay đổi mốc quét lịch sử. Nếu nhập sai số lượng khi chưa ghi lệnh, có thể sửa số ảnh và thử lại cùng mẫu; tệp đã lấy được giữ.

[Bản đồ dự án](PROJECT_MAP.md) · [Giao việc cho Codex PC](docs/CODEX_PC.md) · [Quy ước cho AI](AGENTS.md)

## Chạy trên Windows

1. Tải ZIP bằng nút Code của GitHub và giải nén, hoặc clone kho. Cài Python 3.11 hoặc 3.12 cùng pip từ [python.org](https://www.python.org/downloads/windows/).
2. Mở Start.cmd. Lần đầu cần Internet để cài Pillow vào .venv. Cửa sổ trình duyệt mở trên 127.0.0.1 với cổng ngẫu nhiên. Giữ cửa sổ lệnh mở, nhấn Ctrl+C để tắt sau khi đã dừng quét.
3. Chọn **Nhập ảnh → Thêm ảnh**. Chọn một hoặc nhiều ảnh của cùng lệnh, nhập ngày giờ gửi và nội dung rồi lưu. Chọn ngày đầu để xem riêng ngày đó. Đổi ngày cuối để mở rộng khoảng tìm kiếm.
4. Bấm thẻ ảnh để phóng to, chép ảnh, tải tệp hoặc sửa. Dùng ← → để xem ảnh tiếp theo. Gỡ ảnh chỉ thay đổi liên kết khi lưu lệnh, không xóa dữ liệu nguồn.

## Thử Android và quét tiếp

1. Tải [Android SDK Platform-Tools cho Windows](https://developer.android.com/tools/releases/platform-tools), đặt thư mục platform-tools chứa adb.exe cạnh Start.cmd hoặc thêm vào PATH. Bật [gỡ lỗi USB](https://developer.android.com/tools/adb#Enabling) trên điện thoại. Chỉ cấp quyền cho máy tính cá nhân tin cậy. Tắt gỡ lỗi sau khi dùng.
2. Mở đúng nhóm trên Android, dọc toàn màn hình. Đóng bàn phím, ẩn thông báo nổi và giữ nguyên tỷ lệ chữ, màn hình, giao diện sáng/tối. Chọn đoạn cần thử. Tên nhóm phải phân biệt được với các nhóm khác.
3. Bấm **Quét từ Android**, chọn **Phiên mới**, nhập đúng tên hiển thị rồi **Kiểm tra USB và nhóm**. Chọn **1 màn hình** rồi bắt đầu. Ứng dụng mở từng ảnh, yêu cầu HD nếu có, bấm Lưu trong Zalo và lấy tệp mới thuộc thư mục Zalo, do chính Zalo tạo trong MediaStore. Không chạm máy hay chụp/tải ảnh khác trong khi chạy. Mở bản nháp và **Xem hội thoại** để đối chiếu. Nếu không xác minh được nhóm, ảnh, chú thích hoặc duy nhất tệp vừa lưu, công cụ dừng và giữ mốc.
4. Khi đã kiểm tra đúng nhóm và thấy nội dung, chọn **3 màn hình → Quét tiếp**. Máy cuộn về tin cũ. Mỗi lượt có giới hạn. **Tạm dừng** chờ thao tác hiện tại xong. Giữ tab mở khi đang quét.
5. Nếu rút cáp, đóng trình duyệt hoặc mất điện, mở lại ứng dụng, nối điện thoại, mở **Phiên quét**, chọn đúng số phiên rồi **Quét tiếp**. Khi còn đúng mốc, trình quét thử cuộn một lần. Nếu máy đã cuộn trước khi mất cáp, công cụ thử nhận diện phần chồng lấp và lưu ngay màn hình đó. Nếu khác quá xa, bấm ảnh mốc để phóng to và tự cuộn Zalo về gần vị trí cũ. Không tạo phiên mới để nối phiên cũ.
6. Xem **Cần kiểm tra** để tìm mục thiếu ngày giờ hoặc có thể ghép nhầm. Đối chiếu tin phía trước và sau, sửa nội dung, thêm tệp thiết kế nếu có. Bỏ chọn ô cần kiểm tra rồi lưu. Nếu không xác định được ngày, giữ nháp.

Nếu thiết bị không đọc được qua /dev/tty, trình quét dùng tệp XML tạm tên ngẫu nhiên zg-… trong /data/local/tmp của ADB rồi xóa đúng tệp vừa tạo. Khi mất cáp đột ngột tệp tạm này có thể còn trên thiết bị.

Mốc đo theo màn hình, không phải số lệnh. Tin trước/sau ảnh được giữ riêng ở **Tin nhắn liên quan** và nguồn hội thoại; chú thích lấy từ trình xem ảnh. Ghép lệnh vẫn cần đối chiếu. Bản quét cũ có thể còn ảnh xem trước; bản quét mới dừng nếu không lấy được tệp thật. Quét lịch sử kiểm tra ảnh kề: gặp nhiều ảnh cùng người gửi và nhãn thời gian thì yêu cầu thử tin nhiều ảnh, tránh lấy một ảnh rồi coi là đủ. Việc gom album vẫn là bản nháp dựa trên số lượng chủ máy xác nhận và ranh giới thời gian; chưa có ID album gốc từ Zalo. Bộ lọc ngày không hiện mục chưa rõ ngày; thứ trong tuần không được tự đổi thành ngày. Chưa hỗ trợ tự nhảy đến ngày trong Zalo.

## Lưu trữ

- Trên Windows, dữ liệu nằm ở %LOCALAPPDATA%\ZaloGalaxy gồm archive.sqlite, media và thumb. Dùng biến ZALAGALAXY_HOME nếu cần ổ khác. Chọn thư mục riêng nằm ngoài Git và ngoài thư mục đồng bộ đám mây.
- Schema 2 bổ sung bằng chứng qua nhiều màn hình và nhật ký lấy tệp. Kho cũ được sao lưu bằng SQLite vào thư mục backups trước khi nâng cấp. Nếu mất USB sau khi bấm Lưu, nhật ký giúp tìm lại đúng lần lưu đó; không tự bấm Lưu lần nữa. Các tệp đã lấy trước khi hoàn tất mốc vẫn được giữ; thống kê báo số tệp đang chờ gắn mốc.
- Muốn sao lưu, dừng quét, tắt ứng dụng và chép nguyên thư mục dữ liệu sang ổ riêng. Muốn phục hồi, trỏ ZALAGALAXY_HOME tới bản sao khi mở ứng dụng. Không ghi đè bản cũ khi chưa kiểm tra.
- Dữ liệu lưu trên đĩa không có mã hóa riêng. Giữ máy và bản sao lưu trong tài khoản Windows có quyền truy cập phù hợp. Ảnh chụp có thể chứa thông tin riêng tư của thành viên. Không chia sẻ URL cục bộ, dữ liệu hay log lên repo công khai.
