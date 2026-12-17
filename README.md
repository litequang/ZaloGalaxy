# ZaloGalaxy · Kho lệnh in

**Lấy ảnh thật từ hội thoại trên Windows.** Đã thử 4 màn hình với 4 tệp, tạm dừng/lấy tiếp và khôi phục kết nối ADB. Chọn thử 1/3 màn hình trước khi chạy liên tục; kết quả thiết bị và phần chưa kiểm chứng được cập nhật cuối PROJECT_MAP.md. Chưa xác nhận đã lấy đủ lịch sử cả năm.

Ứng dụng tra cứu cục bộ cho một nhóm sản xuất. Chọn ngày để xem lưới ảnh, gõ từ khóa không dấu hoặc mở đoạn hội thoại quanh ảnh. Có thể dùng kho khi đã rút cáp.

**Nhập nhanh từ cache:** đã chép đủ 10.690 tệp/1,49 GB của nhánh nhóm đã xác minh trong khoảng 4 phút 5 giây, kiểm tra hash hai phía đạt. Công cụ `bulk_transfer.py` giữ nguyên tệp, từng nguồn và tiến độ riêng tại `%LOCALAPPDATA%\ZaloGalaxy\bulk\production-cache`, hỗ trợ dừng/nối; chưa nằm trong lưới ảnh app. Chưa có ngày gửi/tin nhắn cho các tệp cache, chưa xác nhận đủ ảnh HD cả năm. Không lấy ngày sửa file làm ngày gửi. Cách chạy lại và giới hạn ở [báo cáo Bulk Import](docs/BULK_IMPORT_RESEARCH.md).

**Bản thử nghiệm trên Windows.** Trình quét đã lấy được tệp ảnh bằng giao diện Zalo thật: mở ảnh, yêu cầu HD nếu có, bấm Lưu rồi đọc đúng tệp mới qua ADB. Không gọi tệp này là ảnh gốc của người gửi khi chưa có căn cứ. Ảnh chụp chỉ dùng làm mốc và đối chiếu nguồn; nút quét không dùng ảnh chụp thay tệp thiết kế. Chưa đủ điều kiện quét cả năm: còn cần nối các đoạn lịch sử, kiểm chứng phục hồi thực tế và ngày đầy đủ.

**Lấy ảnh trước, ghép tin chữ sau:** mở đúng hội thoại trên điện thoại, vào **Quét từ Android → Lấy ảnh + thời gian + chú thích → Đọc điểm bắt đầu**, chọn tin ảnh rồi lấy lượt 1/3/10 ảnh. Ứng dụng mở từ hội thoại và lướt về ảnh cũ, lưu riêng từng tệp cùng giờ, người gửi và chú thích nếu có; không cần đếm album. Ảnh không có chữ vẫn được lưu để ghép tin rời sau. Nhãn thời gian Zalo được giữ nguyên và hiện trong chi tiết; nếu chỉ có thứ trong tuần thì ngày đầy đủ để trống. Khi lỗi, bấm lại cùng lượt hoặc đọc danh sách lượt dở để tiếp tục. Không thay đổi mốc quét màn hình cũ.

Đã thử trên điện thoại thật 3 tệp liên tiếp, giữ giờ và chú thích; thử lại cùng lượt không tạo thêm bản ghi.

**Lấy từ hội thoại:** mở đúng nhóm trên điện thoại, bấm **Quét từ Android**, nhập/chọn tên nhóm rồi chọn **Phạm vi hội thoại → Thử 1 màn hình** hoặc **Thử 3 màn hình → Lấy ảnh từ hội thoại / Lấy tiếp**. Công cụ lấy từng tệp ảnh cùng ngày/giờ, chú thích và ngữ cảnh tin trước/sau, rồi cuộn về tin cũ. Ảnh kề cùng người gửi và nhãn thời gian được giữ đủ từng trang, nhóm ở dạng nháp để đối chiếu. Sau khi kiểm tra mẫu, chọn **Liên tục về tin cũ** để bỏ giới hạn lượt thử.

**Dừng và nối lại:** **Tạm dừng lấy ảnh** chờ tệp đang lưu xong, giữ nhật ký và mốc trước đó. Bộ đếm phân biệt ảnh đã gắn vào kho với tệp đang hoàn tất mốc. Đóng tab vẫn chạy khi Python và cáp USB còn hoạt động. Sau khi mở lại app, dùng **Lấy ảnh từ hội thoại / Lấy tiếp** để tìm lại phiên dở cùng nhóm; nếu có nhiều phiên, dùng **Đọc điểm bắt đầu** để chọn. Giữ vị trí điện thoại gần mốc đã lưu. Vị trí không khớp, cuộc gọi hoặc lỗi USB làm công cụ dừng, không tự bỏ qua ảnh. Tin chữ quanh ảnh được giữ làm bằng chứng; lấy toàn bộ tin chữ riêng và ghép tự động theo thời gian chưa hoàn thiện.

**Ngày gửi:** giữ nhãn gốc của Zalo. Với chế độ hội thoại mới, ngày tương đối được quy đổi theo lịch điện thoại đã ghi tại lúc lấy; thứ/ngày thiếu năm được truy ngược theo mốc ảnh mới hơn và đánh dấu nguồn quy đổi. Ngày từ thứ có thể mơ hồ nếu cách nhiều tuần, cần đối chiếu. Dữ liệu cũ chưa được tự điền lại ngày. Nút **Lướt ảnh về trước** vẫn chỉ đi trong tập ảnh Zalo đang nạp.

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

Mốc đo theo màn hình, không phải số lệnh. Tin trước/sau ảnh được giữ riêng ở **Tin nhắn liên quan** và nguồn hội thoại; chú thích lấy từ trình xem ảnh. Ghép lệnh vẫn cần đối chiếu. Bản quét cũ có thể còn ảnh xem trước; bản quét mới dừng nếu không lấy được tệp thật. Chưa có ID album gốc từ Zalo; các tin riêng cùng phút có thể bị gom nháp. Bộ lọc ngày không hiện mục chưa rõ ngày. Chưa hỗ trợ tự nhảy đến ngày trong Zalo; khi không khớp mốc hoặc không cuộn thêm được, ứng dụng dừng để kiểm tra, chưa coi đó là bằng chứng đã lấy hết lịch sử.

## Lưu trữ

- Trên Windows, dữ liệu nằm ở %LOCALAPPDATA%\ZaloGalaxy gồm archive.sqlite, media và thumb. Dùng biến ZALAGALAXY_HOME nếu cần ổ khác. Chọn thư mục riêng nằm ngoài Git và ngoài thư mục đồng bộ đám mây.
- Schema 2 bổ sung bằng chứng qua nhiều màn hình và nhật ký lấy tệp. Kho cũ được sao lưu bằng SQLite vào thư mục backups trước khi nâng cấp. Nếu mất USB sau khi bấm Lưu, nhật ký giúp tìm lại đúng lần lưu đó; không tự bấm Lưu lần nữa. Các tệp đã lấy trước khi hoàn tất mốc vẫn được giữ; thống kê báo số tệp đang chờ gắn mốc.
- Muốn sao lưu, dừng quét, tắt ứng dụng và chép nguyên thư mục dữ liệu sang ổ riêng. Muốn phục hồi, trỏ ZALAGALAXY_HOME tới bản sao khi mở ứng dụng. Không ghi đè bản cũ khi chưa kiểm tra.
- Dữ liệu lưu trên đĩa không có mã hóa riêng. Giữ máy và bản sao lưu trong tài khoản Windows có quyền truy cập phù hợp. Ảnh chụp có thể chứa thông tin riêng tư của thành viên. Không chia sẻ URL cục bộ, dữ liệu hay log lên repo công khai.
