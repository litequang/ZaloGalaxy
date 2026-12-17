# ZaloGalaxy · Bản đồ cho người phát triển và AI

**Bulk Import: đã chép đủ 10.690/10.690 tệp của nhánh cache nhóm đã xác minh.** Tổng nguồn 1.485.911.454 byte; lưu 9.836 blob khác nhau, 1.362.281.102 byte, giữ riêng đủ 10.690 bản ghi nguồn. Lượt toàn bộ mất 244,60 giây gồm kiểm tra hash hai phía và audit cục bộ, dùng lại 100 tệp lô thử, chép mới 10.590. Kiểm kê lại đúng nhánh sau copy: không tệp thêm, mất hoặc đổi size/mtime. Chưa xác nhận đủ lịch sử/HD hoặc gắn ngày gửi cho mọi tệp. Xem [báo cáo và cách lặp thử](docs/BULK_IMPORT_RESEARCH.md).

**Giữ nguyên app và kho hiện tại.** `bulk_probe.py` là công cụ khảo sát riêng, giới hạn 1–20 tệp, manifest phải có hai mẫu đối chiếu và khớp thiết bị/nhóm. Kho thô và tiến độ ở ngoài Git; không đổi schema, orders hoặc checkpoint cũ. Bộ đọc UI dự phòng trong `tools/android` giải quyết NUL làm `uiautomator dump` lỗi 137; chỉ dùng ở công cụ khảo sát, chưa nối vào worker/giao diện app. Ảnh trắng chủ máy gửi đã xác minh trong chính nhóm sản xuất; không gửi thêm ảnh. Ứng dụng vẫn giữ worker tạm dừng ở 11 màn hình/6 vị trí ảnh.

Kiểm chứng cuối lượt: 78 unittest, `node --check web/app.js`, Edge smoke đạt. SHA-256 cục bộ của toàn bộ nguồn khớp nhật ký, nhật ký copy quick_check đạt, 10.690 nguồn đều complete. Toàn bộ hàng của runs/frames/orders/observations/exports khớp bản sao trước khảo sát, kho chính quick_check đạt. Kho thô mới ở `%LOCALAPPDATA%\ZaloGalaxy\bulk\production-cache`, ngoài Git, nhật ký riêng schema 1; kho chính vẫn schema 2 và checkpoint cũ. Tất cả mục mới để trống ngày gửi, không tự ghép tin. Không bật đồng thời công cụ copy và worker.

Tiếp theo: lập chỉ mục tin/ngày độc lập, tách thumbnail đúng để tìm ứng viên trong kho thô, giữ độ không chắc chắn và chỉ tải bù phần thiếu/chưa đủ chất lượng. Chưa đưa 9.836 blob vào lưới ảnh của app hoặc tự chuyển JXL; bản thô được ưu tiên giữ nguyên. Thử mất luồng giữa tệp đạt với fixture tổng hợp, pause/nối thật đạt trên lô 100; chưa rút cáp vật lý giữa lô lớn.

**Trạng thái v0.3 thử nhỏ** · Kho ảnh cục bộ Python + SQLite + trình duyệt. Đã lấy tệp bằng nút Lưu và yêu cầu HD trên Zalo Android thật qua ADB, gồm mẫu 2 ảnh và lượt lướt 3 ảnh độc lập kèm giờ/chú thích. Hướng chính mới là lấy từng ảnh từ trình xem mở qua hội thoại, không chờ đếm album; giữ thời gian và chú thích, ghép tin chữ rời sau. Chưa quét cả năm; ngày đầy đủ còn thiếu ở một số ảnh. Không coi bản nháp là lệnh đã xác nhận.

**Mẫu nhiều ảnh đã đạt:** đã lấy đủ 2 tệp theo số lượng chủ máy xác nhận, giữ thứ tự bằng chỉ số pager Android, lưu chung một bản nháp kèm ngày/giờ/người gửi và tin liên quan. Chưa tự suy số ảnh của mọi album khi quét hàng loạt.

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
| bulk_probe.py; tests/test_bulk_probe.py | Thử copy thô 1–20 tệp từ manifest nhóm đã đối chiếu hai mẫu; kiểm tra thiết bị, nhóm, size/mtime, hash, ảnh giải mã được; tiến độ riêng, không suy ngày gửi | Khảo sát cache và thử pause/retry, chưa phải importer UI toàn lịch sử |
| bulk_transfer.py; tests/test_bulk_transfer.py | Copy toàn allowlist đã xác minh, lô mặc định 100, luồng tar nhị phân, hash hai phía, SQLite riêng, pause/nối, giữ bản lỗi và phiên bản cũ; sent_at rỗng | Chép thô nhanh; chưa quét chỉ mục tin, chưa tích hợp UI hoặc tự ghép |
| tools/android/ZgUiDump.java, build_ui_helper.py, ui_dump.py; tests/test_ui_helper.py | Bộ đọc UI tùy chọn qua quyền ADB hiện có; XML hợp lệ, giữ mã UTF-16 gốc khi thay ký tự lỗi; nhập chỉ ô tìm kiếm Zalo; build JDK/D8 ngoài Git | NUL trong nhãn UI làm công cụ hệ thống dừng; không cài hoặc sửa APK |
| app.py | HTTP trên 127.0.0.1, token phiên ngẫu nhiên, kiểm tra Origin, khóa ADB trong tiến trình | API hoặc bảo vệ cục bộ |
| android.py · Phone, parse | ADB, xác minh đúng tiêu đề nhóm và ô chat, lọc node, chụp và cuộn | Khác biệt phiên bản Android hoặc Zalo |
| android.py · propose | Gom ImageView cùng hàng và tìm chữ lân cận | Chú thích, album, ngày giờ |
| android.py · alignment | So ảnh xám trong vùng hội thoại, thử dịch dọc về tin cũ | Khôi phục sau cuộn |
| android.py · Phone.scroll | Cuộn chậm 15% chiều cao chatlinelist thực tế; dừng nếu kích thước/vùng chat đổi | Giữ phần chồng lấp giữa hai mốc |
| zalo_export.py | Trình xem Zalo đã khảo sát: photo_origin_view, view_hd_image, menu_photo_download, home; MediaStore theo cửa sổ 122 giây, kiểm tra thư mục và owner Zalo, nhật ký trước khi Lưu | Lấy tệp thật, ngày/giờ/chú thích, phục hồi sau Lưu |
| zalo_export.py · move_viewer, collect_confirmed_album, verify_single | Sự kiện uiautomator events có FromIndex/ToIndex của ViewPager; mẫu nhiều ảnh theo số lượng người vận hành xác nhận; kiểm tra hai phía và giữ ảnh trùng byte thành các vị trí riêng | Thứ tự, ranh giới ảnh kề, thử album |
| zalo_export.py · viewer_info, viewer_position, collect_photo_stream | Lướt về ảnh cũ, lấy từng tệp độc lập, giữ chỉ số trang và nhãn thời gian; phục hồi sau Lưu hoặc chuyển trang; không suy album | Lượt ảnh 1/3/10 từ hội thoại |
| zalo_export.py · collect_message_photos; send_date.py | Lấy đủ nhóm trang cùng người gửi/nhãn thời gian ở dạng nháp; quy đổi nhãn ngày theo lịch điện thoại và mốc mới hơn, giữ nguồn quy đổi | Lấy ảnh từ hội thoại, ngày tương đối và truy ngược |
| archive.py · import_photo_stream, pending_streams; POST photo_sources/photos | Lưu mỗi ảnh một bản nháp, message chứa ngày/giờ/người gửi/chú thích/nhãn gốc; text_link_state đánh dấu ảnh chưa có chữ; dùng lại cùng key khi thử lại | Nhập ảnh trước, tin chữ rời sau |
| photo_walk.py · step, Job; POST photo_start/photo_pause/photo_status | Chạy nền liên tục về ảnh cũ, một tệp và một transaction/mốc; giữ vị trí trước/sau chuyển trang, dừng giữa ảnh; dùng lại mẫu có cùng nguồn/chỉ số/metadata | Phiên ảnh liên tục và phục hồi |
| photo_walk.py · conversation_step; POST photo_sessions | Worker quét hội thoại, thử 1/3 bước hoặc liên tục; tìm phiên dở không dùng ADB, đếm tệp đã lưu chờ hoàn tất mốc | Nối cùng phiên sau mở lại app |
| archive.py · import_selected_album, pending_albums; POST album_sources/album | Một tin mẫu được nhập có thể thử lại cùng key; bằng chứng và metadata từng ảnh trong JSON images; không thay đổi runs.last | Nhập mẫu nhiều ảnh và nối lượt dở |
| archive.py · store, save, query | SHA-256, thumbnail, phiên bản khi sửa, tìm kiếm không dấu, 48 mục mỗi trang | Lưu và tra cứu |
| archive.py · scan, context | Transaction của một màn hình, mốc cuối, ngữ cảnh ba màn hình | Lỗi, nối phiên, chống trùng |
| archive.py · setup, observations, exports | Schema 2, sao lưu SQLite trước nâng cấp, bằng chứng cùng ảnh ở nhiều mốc, nhật ký tệp ngoài transaction của mốc | Tương thích kho cũ và lấy lại tệp sau ngắt USB |
| web/index.html, style.css, app.js | Bộ lọc, thư viện, trình xem và sửa, vòng quét từng bước | UX |
| tests/test_archive.py, test_http.py | Kiểm thử tổng hợp, ngắt kết nối, ghi lỗi, HTTP | Hồi quy |
| tests/test_scanner.py | Fixture giả lập Zalo/MediaStore, tệp HD, tin trước/sau, album nhiều hàng, ảnh trùng ở vị trí khác, mép bị cắt, nâng cấp kho và mất USB sau Lưu | Hồi quy bộ quét và lấy tệp |
| tests/browser_smoke.py, .github/workflows/check.yml | Playwright + Edge trên Windows, không dùng điện thoại | Kiểm thử giao diện |

## Luồng và hợp đồng dữ liệu

- GET list nhận start, end (YYYY-MM-DD), q, run, draft, skip. Các ngày thiếu được lưu bằng chuỗi rỗng. Lọc theo ngày không trả về ngày chưa biết. GET context?frame=N trả mốc được chọn cùng hai mốc kề trong chính phiên đó.
- POST upload nhận byte tệp do người dùng chọn, trả name và kind=file. POST save nhận day, at (HH:MM), sender, note, images, draft. Khi sửa phải gửi id và version để chống ghi đè. Nguồn ảnh gồm file do người dùng chọn, crop cắt từ màn hình hoặc screen chụp hội thoại.
- POST run tạo runs(id,title,last,created). POST device kiểm tra USB và đúng tên nhóm nếu đã nhập, không trả serial. POST step lấy tệp thật từ các tin ảnh trong đúng một màn hình. Trình duyệt chỉ cho thử 1 hoặc 3 màn hình. Tạm dừng chặn bước kế, không hủy transaction đang chạy.
- Trên bản Zalo đã khảo sát, tin ảnh là ViewGroup gộp có nhãn [Hình ảnh]. Chú thích được đối chiếu sau chuẩn hóa khoảng trắng với tv_caption; người gửi và giờ lấy từ action_bar_title/action_bar_subtitle. Chế độ hội thoại mới giữ lịch điện thoại tại lúc lấy và nguồn quy đổi cho ngày tương đối/thứ/ngày thiếu năm; mốc truy ngược được lưu qua màn hình chỉ có chữ. Ngày từ thứ vẫn có thể mơ hồ khi cách nhiều tuần. Các chế độ cũ giữ nguyên hành vi ngày còn trống. Không lấy hạn giao hàng trong chú thích làm ngày gửi.
- images kind=file có thể có source=zalo-save, width, height, bytes, sha256 và quality=hd-requested/zalo-available. Đây là tệp Zalo cho phép lưu, chưa khẳng định ảnh gốc người gửi. Ảnh màn hình vẫn giữ cục bộ làm mốc và bằng chứng.
- observations(frame,ordinal,order_id,payload) giữ vùng ảnh, tin trước/sau/cùng ô và nguồn ở từng mốc. Chống trùng cần vị trí dịch chuyển, cạnh còn nhìn thấy, nhãn/giờ và pixel khớp trong vùng chồng lấp; không gom lệnh chỉ vì cùng hash ảnh. exports(key,payload) giữ ý định trước nút Lưu, URI vừa tạo và kết quả tệp trước transaction của mốc. Nếu có nhiều tệp mới hoặc không xác minh owner/thư mục Zalo thì dừng. Tệp chờ hoàn tất mốc được giữ và đếm riêng.
- frames(id,run,photo,nodes) là nguồn ảnh và node theo thứ tự giao diện, không phải toàn bộ DB của Zalo. orders(frame,day,at,sender,note,images,draft,terms,version) là bản ghi có thể chỉnh. Không sửa nguồn theo bản ghi. Chỉ mục ngày phục vụ lọc, terms được tìm bằng instr sau khi bỏ dấu.
- media và thumb lưu theo SHA-256. Ghi tệp tạm và đổi tên trước khi commit SQLite. Có thể còn tệp rời nếu ứng dụng bị ngắt khi ghi. Không tự xóa tệp. Mốc last, khung hình và bản nháp cùng transaction. Thao tác trên điện thoại nằm ngoài transaction.

## Phục hồi

| Trạng thái quan sát được | Hành động |
|---|---|
| Phiên chưa có last | Ghi màn hình đang mở |
| Khớp last | Thử cuộn một bước về trước rồi cần thấy phần chồng lấp |
| Đã cuộn trước lúc mất cáp | Ghi màn hình đang thấy nếu khớp phần chồng lấp, không cuộn thêm |
| Mất kết nối, nhóm lạ, sai hướng, hết lịch sử, không khớp hoặc lỗi ghi | Dừng, giữ last. Người dùng chọn lại phiên và đối chiếu ảnh mốc |

Giới hạn hiện tại là so hình gần đúng, có thể sai với mẫu lặp lại, đổi tỷ lệ hoặc ảnh đang tải. Đã thêm đối chiếu cùng lần xuất hiện qua hai mốc, nhưng vẫn có thể tạo bản nháp trùng khi không đủ chứng cứ. Ảnh chỉ hiện phần tiêu đề/chú thích ở mép có thể không mở được bằng node gộp; công cụ dừng và giữ mốc. Mẫu 2 ảnh đã lấy tệp thật theo số lượng chủ máy xác nhận; album nhiều hàng/số lượng khác và tự nhận diện mọi album vẫn cần thử. Quét lịch sử dừng với ảnh kề cùng người gửi/nhãn thời gian chưa rõ số lượng; chưa được coi lịch sử đã đầy đủ. Phiên không tự tìm lại một ngày sau khi Zalo nhảy xa. Chỉ chạy một phiên bản ứng dụng với một điện thoại tại một thời điểm.

## Hàng đợi công việc

- **P0 · Codex PC** Một màn hình/tệp thật đã thử. Cần hoàn tất 3 màn hình liền mạch, ngày đầy đủ và album trên thiết bị; tiếp tục dùng dữ liệu giả lập cho kiểm thử repo.
- **P0 · Chất lượng ảnh** Đã xác minh nút HD/Lưu và tệp từ MediaStore. Cần thử ảnh lớn/ảnh hết hạn và album đủ từng ảnh, đo chất lượng so với tệp người gửi nếu có. Không gọi tệp Zalo lưu được là ảnh gốc nếu chưa đối chiếu.
- **P1 · Độ đầy đủ** Theo dõi mốc ngày qua nhiều màn hình và tin chồng lấp, thử hai người gửi xen kẽ, qua nửa đêm và cùng mẫu nhiều lần. Thêm cách ghép/tách bản nháp, đánh dấu trùng có hoàn tác.
- **P1 · Phục hồi thực địa** Thử rút cáp và khởi động lại, so thứ tự với lượt quét liền mạch. Đo thiếu, trùng và tỷ lệ ghép sai trên một ngày thật trước khi nâng giới hạn.
- **P2** Sau khi dữ liệu ổn định mới cân nhắc đóng gói .exe và tối ưu kho lớn. Không ghi dữ liệu thật vào bộ cài.

Sau từng thay đổi cập nhật trạng thái, tệp phụ trách, lỗi còn lại và bước kiểm chứng tiếp theo tại đây.

### Chuẩn bị thử cuộn liên tiếp

- Giảm cử chỉ cuộn từ 30% chiều cao màn hình/780 ms xuống 15% chiều cao vùng hội thoại/1200 ms. Dùng bounds chatlinelist vừa đọc, kiểm tra kích thước với lần chụp; không có đúng một vùng hợp lệ thì không gửi cử chỉ. Mục đích là giảm quán tính làm mất phần chồng lấp; mức cải thiện thực tế chưa được đo.
- Thêm hồi quy cho cử chỉ trong vùng chat, đổi kích thước, thiếu/trùng node, bounds không hợp lệ và sai nhóm. Không thay thuật toán khớp mốc, không đặt lại phiên cũ.
- ADB còn kết nối nhưng Zalo không ở màn hình trước trong lần kiểm tra mới nhất. Đang chờ chủ máy mở lại đúng hội thoại để đo cuộn và thử 3 màn hình; vẫn chưa sẵn sàng quét toàn bộ lịch sử. Tự xác định số ảnh album và thử rút cáp thực tế vẫn còn mở.
- Kiểm tra thay đổi cuộn: 33 unittest, kiểm tra cú pháp JavaScript và Edge browser smoke đều đạt.
- Chủ máy chọn hướng nhập mới: lấy ảnh từ thư viện của đúng nhóm, giữ ngày/giờ/người gửi/chú thích của từng ảnh; lấy tin chữ riêng và đề xuất ghép tin trước/sau gần nhất theo thời gian. Không bắt buộc xác minh số ảnh album trước khi lưu từng ảnh. Giữ nguồn riêng và nhóm ghép ở dạng nháp; không suy ra tin rời chắc chắn thuộc một ảnh. Cần thử lượt thư viện nhỏ trước khi mở rộng; chưa có lượt thư viện hàng loạt đã kiểm chứng.
- Khảo sát đường thư viện: từ hội thoại đã xác minh, chọn nút tùy chọn có nhãn ngữ nghĩa trong actionbar_trailing_container, xác minh lại tên nhóm ở bảng tùy chọn rồi chọn cel_option_media_stored. Màn hình Ảnh, file, link có media_store_container, bộ lọc stored_media_search_by_sender/stored_media_search_by_time và các hàng photo_tab_item. Mỗi hàng chỉ là một node FrameLayout không có bounds từng ảnh; chạm tâm hàng đầu không mở trình xem, chưa có đường tự chọn ô ảnh đã xác minh. Đã nhờ chủ máy mở một ảnh trong thư viện để thử chuyển/lưu liên tiếp. Cuộc gọi Zalo xuất hiện trước khi thử; bộ chặn dừng, chưa có tệp hay mốc mới. Không suy tổng ItemCount của pager thành toàn bộ lịch sử.

### Lấy ảnh độc lập kèm thời gian và chú thích

- Chủ máy xác nhận trình xem mở từ hội thoại rồi lướt mới có thông tin gửi; trình xem từ thư viện không cung cấp cùng metadata. Ưu tiên đường hội thoại, không tiếp tục lấy bộ đếm ảnh làm nhãn thời gian. viewer_info đợi có người gửi và giờ trước khi Lưu.
- Đã lấy thực tế liên tiếp 3 tệp độc lập, đều có giờ/người gửi/chú thích. Một ảnh có ngày đầy đủ từ nguồn, hai ảnh chỉ có nhãn thứ nên giữ day rỗng cùng subtitle nguyên văn. Không áp ngày của ảnh đầu lên ảnh sau. Ba tệp đã đối chiếu SHA-256; thử lại cùng key tạo 0 bản ghi mới. Các mốc quét cũ không đổi.
- UI mới Quét từ Android → Lấy ảnh + thời gian + chú thích: đọc điểm bắt đầu, chọn tin, lấy lượt 1/3/10 ảnh. Giữ key và nguồn khi thử lại, có danh sách lượt dở sau khởi động lại. Mỗi lượt lưu xong toàn bộ trước khi dừng. Đây là lượt thử có giới hạn, chưa có vòng tự nối mọi đoạn lịch sử hoặc tạm dừng giữa từng ảnh.
- Ảnh thiếu chú thích vẫn được lưu với text_link_state=awaiting-text. images.message giữ metadata gốc để ghép tin chữ về sau; giao diện chi tiết hiện nhãn Zalo, ngày còn thiếu và trạng thái chờ chữ. Chưa có lượt lấy tin chữ riêng hoặc bộ ghép thời gian tự động.
- 39 unittest đạt, JavaScript syntax và Edge smoke đạt; kiểm thử gồm ảnh không chú thích, không kế thừa nhầm ngày, ảnh cùng byte ở các trang khác nhau, mất USB sau Lưu/sau chuyển trang, bộ đếm không phải giờ gửi, retry giữ key. Rút cáp thật và quét toàn bộ vẫn chưa đạt kiểm chứng.
- Menu ảnh có mục Xem tin nhắn gốc. Đã xác minh đường về nhóm trên một ảnh; phép thử với ảnh khác chưa xác minh được hội thoại sau chuyển nên dừng, chưa dùng để tự điền ngày.

### Phiên lấy ảnh liên tục

- Chủ máy yêu cầu bật lấy lần lượt đến hết. Thêm nút Lấy liên tục về ảnh cũ và Tạm dừng lấy ảnh; không còn giới hạn 1/3/10 ở chế độ này. Đã bật worker nền trên đúng nhóm được xác minh, từ tin ảnh đã chọn. Đóng tab không hủy worker; phải giữ ứng dụng Python chạy.
- Mỗi ảnh được gắn vào kho và cập nhật con trỏ cùng một transaction. exports tiền tố photo-walk/ giữ nguồn, vị trí, tổng số trang đang nạp, phase save/advance/moving, metadata và bản ghi từng trang. Không thay schema hay mốc của các phiên quét màn hình cũ. Mất USB sau Lưu dùng lại nhật ký tệp; sau cuộn đối chiếu chỉ số trước/sau. Không gom ảnh chỉ vì cùng hash.
- Dùng lại tệp/bản ghi thử trước khi nguồn hội thoại, metadata neo, tổng pager và chỉ số khớp. Kiểm tra thực tế ban đầu: worker chạy, đã ghi mốc 4 ảnh gồm 1 mới và 3 dùng lại; không tạo bản ghi mới ở các vị trí thử cũ. Số này là tiến độ tại lần kiểm tra, không phải tổng cuối. Edge kiểm tra ứng dụng thật thấy tiến độ, nút tạm dừng bật và không có lỗi JavaScript; không bấm dừng phiên đang chạy.
- Tạm dừng chờ ảnh hiện tại được ghi rồi không chuyển ảnh kế. Khi khởi động lại ứng dụng, Đọc điểm bắt đầu liệt kê phiên chưa xong để nối cùng key. Nếu điện thoại đổi khỏi ảnh đang neo hoặc tập trang thay đổi, dừng giữ mốc. Hiện chưa tự tìm lại neo nếu người dùng đã chuyển sang màn hình khác.
- Tới index 0 của tập ảnh đang nạp sẽ dừng và báo rõ chưa xác nhận hết lịch sử nhóm; không suy tập pager là toàn bộ hơn một năm. Chưa có đường tự nối sang các đoạn Zalo chưa nạp. Ảnh hết hạn/không có giờ hoặc cuộc gọi làm worker dừng giữ tiến độ, không tự bỏ qua ảnh.
- Kiểm tra: 46 unittest, JavaScript syntax và Edge smoke đạt. Thêm kiểm thử pause worker đang lấy một ảnh, khóa thiết bị, ghi lỗi sau Lưu, mất USB sau chuyển trang, ảnh trùng byte ở vị trí khác, nhảy trang thủ công cùng metadata, tái dùng mẫu và ranh giới tập đang nạp; Edge kiểm tra bắt đầu, khóa điều khiển và tạm dừng. Thử mất cáp vật lý vẫn chưa thực hiện có kiểm soát.
- Điều chỉnh theo chủ máy: nhãn thực tế có dạng thứ/giờ và số ngày trước (ví dụ giả lập: Thứ ba, 4 ngày trước, 5 ngày trước). Chủ máy cho phép truy ngược để nhận diện lịch, đồng thời yêu cầu ưu tiên lấy hết dữ liệu thô rồi xử lý ngày sau. Không dùng hạn chế cũ “không suy ngày từ thứ” để chặn yêu cầu mới; khi triển khai cần giữ nhãn gốc, mốc tính và nguồn suy ra để đối chiếu. Parser hiện vẫn chưa xử lý đủ những dạng này.
- Đã tạm dừng sau mốc 6 ảnh để kiểm tra nhãn rồi bật lại cùng phiên theo yêu cầu lấy trước/xử lý sau, không đặt lại mốc. Trước khi bật lại đã lưu mẫu lịch/múi giờ của chính điện thoại trong exports tiền tố photo-clock/ (chỉ cục bộ); kết hợp epoch của từng ý định Lưu để xử lý nhãn tương đối sau này. Chưa sửa ngày của các bản ghi đã nhập. Mẫu lịch được ghi bằng thao tác cục bộ trong phiên phát triển, chưa có cơ chế ghi tự động trong Job.

## Nhật ký Windows · 17/12/2026

- Giai đoạn 1: clone kho vào máy Windows, đọc đủ bốn tài liệu, fetch và xác nhận nhánh main sạch. Tạo `.venv` bằng Python 3.14, cài Pillow và Playwright; Node.js 22 và Edge hoạt động. Cài Platform-Tools chính thức trong thư mục được Git bỏ qua.
- Chạy ứng dụng trên 127.0.0.1, dữ liệu ở `%LOCALAPPDATA%\ZaloGalaxy` ngoài repo. Kiểm thử nền: 9 unittest đạt, `node --check web/app.js` đạt, Edge browser smoke đạt.
- ADB chưa thấy thiết bị tại thời điểm kiểm tra. Chưa đọc hội thoại, chưa lấy ảnh thật, chưa kiểm chứng lưu ảnh Zalo hay rút cáp thực tế. Tiếp theo: cải thiện giữ ngữ cảnh/album và chống trùng bằng fixture giả lập, sau đó thử 1 rồi 3 màn hình khi điện thoại sẵn sàng. Chưa cho phép suy diễn đã đủ điều kiện quét cả năm.
- Giai đoạn 2: ADB đã kết nối, xác minh đúng tiêu đề và ô chat; chỉ giữ tên nhóm/nodes/tệp ở kho riêng trên Windows. Khảo sát thực tế xác nhận nhãn tin ảnh gộp, trình xem, nút HD và Lưu; lấy tệp mới qua MediaStore, xác minh owner com.zing.zalo và thư mục Zalo. Một mốc thử đã ghi 2 tệp ảnh thật, kèm người gửi/giờ/chú thích; 1 mục chưa rõ ngày, không mục nào thiếu giờ. Bản xem trước của phiên thử cũ được giữ nguyên.
- Đã gặp sai khác khoảng trắng trong chú thích, ảnh bị cắt ở mép, vị trí lệch mốc và thời điểm ADB mất/hiện lại thiết bị. Các bước không xác minh được đều dừng, không đổi mốc; tệp đã lấy được giữ trong nhật ký. Chưa hoàn tất lượt 3 màn hình hoặc phép so sánh rút cáp có kiểm soát; chưa đo đầy đủ/sai/trùng trên một ngày thật.
- Bước tiếp theo: ổn định vị trí mốc để chạy tiếp 3 màn hình; thử một album nhiều ảnh do chủ máy mở, xác minh chỉ số/thứ tự và cách chọn từng ảnh, rồi mới bổ sung tự động xuất album. Cần xác minh ngày đầy đủ cho UI chỉ hiện thứ, đo trùng/thiếu thực tế và thử rút cáp cả trước/sau Lưu. Chưa mở quét hơn một năm.
- Kiểm tra giai đoạn 2: 23 unittest giả lập đạt, node --check web/app.js đạt, Edge browser smoke đạt (gồm Tạm dừng trong bước đang chạy, không gửi bước thứ hai). Đã bổ sung kiểm thử URI mới mơ hồ, tệp không thuộc Zalo, phục hồi viewer sau mất USB, ngày hẹn trong chú thích, mép ảnh bị cắt và sao lưu/nâng cấp kho cũ. Lượt thực tế 3 màn hình chưa đạt vì lệch vị trí hoặc cây UI tạm thời không đọc được; không ghi tăng mốc trong các lần dừng này.
- Giai đoạn 3 · tiếp nhận album mẫu: chủ máy đã mở album, nhưng lần kiểm tra đầu gặp màn hình cuộc gọi Zalo, sau đó ADB mất thiết bị. Không thao tác vào cuộc gọi, không chạm album, không thay đổi mốc. Chưa xác minh được số ảnh hay đường xuất album. Đã bổ sung chặn rõ ràng call_main_frame trong cả đọc hội thoại và trình xem, kể cả khi các node của màn hình cũ còn phía sau lớp cuộc gọi. Kiểm tra: 25 unittest đạt, node --check đạt, Edge browser smoke đạt. Chờ kết nối lại và album mẫu để tiếp tục khảo sát.
- Sau khi cắm lại: ADB hoạt động, màn hình chủ máy mở là kho Ảnh/Video dùng chung của nhóm. Quay lại theo nút home thực tế và đóng bảng thông tin nhóm, xác minh chính xác nhóm đã cho phép từ tiêu đề lưu cục bộ. Hai tin ảnh đang thấy chỉ cung cấp nhãn [Hình ảnh], không có nhãn/số lượng album; chưa thể suy ra chúng thuộc cùng một lần gửi. Đã yêu cầu mẫu cụ thể: mở lớn một ảnh trong một tin nhắn chứa ít nhất hai ảnh gửi cùng lúc. Không ghi thêm lệnh, không dịch chuyển mốc hay quét lịch sử trong bước khảo sát này.
- Lần khảo sát tiếp: xác minh đúng nhóm ở đoạn chủ máy đã chọn, mở ảnh từ bounds thực tế của tin ảnh nằm trọn trong vùng hội thoại. Trình xem vẫn chỉ có photo_origin_view/media_view_pager; layout_indicator_slider không có node con, không có chỉ số dạng 1/N trong text/content-desc. Thử Windows OCR cục bộ để tìm chỉ số ở thanh trên/dưới cũng chưa thấy; ảnh và kết quả OCR chỉ giữ trong kho riêng ngoài Git. Đang yêu cầu số lượng/chỉ báo từ chủ máy để đối chiếu. Một cuộc gọi Zalo tiếp tục xuất hiện trước thử chuyển ảnh; bộ chặn dừng đúng trước mọi thao tác chuyển/lưu. Chưa có tệp/lệnh/mốc mới, chưa xác nhận được thành viên và thứ tự album.
- Chủ máy xác nhận mẫu có 2 ảnh. Đã kiểm tra hai ảnh khác nhau có cùng người gửi/nhãn thời gian/chú thích, ảnh sau cặp mang thời điểm khác. Sự kiện Android trả chỉ số trang thật dù XML không có chỉ báo; ItemCount là toàn bộ bộ ảnh đang nạp, tuyệt đối không coi là số ảnh của album. Không dùng hash để đếm trang.
- Mẫu 2 ảnh thực tế đã lấy và ghi thành một bản nháp: 2 tệp từ Zalo, thứ tự 1–2, đủ ngày và giờ, kèm 2 ứng viên tin nhắn liên quan. Không thay đổi các mốc quét trước. Toàn kho hiện có 4 ảnh từ tệp; dữ liệu và chỉ số trang thật chỉ ở máy Windows. Chỉ xác nhận đã lấy đúng mẫu 2 ảnh do chủ máy chỉ định, chưa khẳng định tự nhận diện album bất kỳ.
- Thêm UI Thử lấy một tin nhiều ảnh, chọn nguồn/số lượng, giữ key khi thử lại, lấy lại mẫu đang dở. Có thể điều chỉnh số lượng chưa hoàn tất mà không xóa tệp cũ. Quét lịch sử hiện kiểm tra ảnh kề và dừng khi gặp nhóm cùng người gửi/nhãn thời gian chưa rõ số lượng. Hạn chế còn lại: chưa có ID album độc lập; các tin riêng cùng phút có thể cần đối chiếu thủ công; lắng nghe sự kiện pager làm lượt thử chậm hơn; chưa vượt qua phép thử 3 màn hình/quét cả năm.
- Kiểm tra giai đoạn mẫu 2 ảnh: 31 unittest đạt, node --check đạt, Edge browser smoke đạt (thêm chọn tin mẫu và giữ key sau lỗi USB). Tệp thật đã đối chiếu SHA-256/kích thước và thứ tự 1–2; bằng chứng có cả before/after, đủ ngày giờ. Kiểm thử giả lập gồm hai trang byte giống hệt vẫn giữ hai vị trí, sửa số lượng chưa hoàn tất không tải lại, và chặn quét lịch sử trước khi chỉ lấy một thành viên của cặp.

### Bàn giao bản quét hội thoại và quy đổi ngày đang phát triển

- Worker và ứng dụng đã dừng. SQLite quick_check đạt; đã sao lưu DB cục bộ vào backups. Kho, ảnh, key phiên và nhật ký thiết bị ở ngoài Git; không đặt lại mốc cũ. Mã được lưu trên nhánh `wip/conversation-bulk-dates` để tiếp tục, chưa nghiệm thu chạy hàng loạt.
- `send_date.py` xử lý ngày đầy đủ, Hôm nay/qua/kia, N ngày trước, thứ và ngày thiếu năm. Giữ nhãn gốc và nguồn quy đổi. Chế độ hội thoại bật truy ngược theo mốc ngày/giờ; nhãn thứ vẫn có thể mơ hồ khi cách nhiều tuần. Chưa điền lại ngày dữ liệu đã nhập.
- `zalo_export.collect_message_photos` lấy các trang kề cùng người gửi/nhãn thời gian, giữ thứ tự và metadata từng tệp; đối chiếu giờ/chú thích nguồn trước khi Lưu. Đây là nhóm nháp có cờ không chắc chắn: tin riêng cùng phút có thể bị gộp, chưa có ID album gốc.
- `archive.scan` giữ tin trước/sau, xử lý từ mới về cũ để truyền mốc ngày, hoãn ảnh quá sát mép và tái dùng nhóm trang trong một màn hình. `android.alignment_details` thêm neo node duy nhất kèm đối chiếu pixel cho bước cuộn ngắn.
- `photo_walk.conversation_step` và Job giữ run/mốc theo màn hình, có giới hạn thử nội bộ tối đa 3 bước. UI thêm Quét hàng loạt từ hội thoại, còn đang phát triển. Chế độ lướt ảnh cũ chỉ đến đầu tập pager đang nạp, không xác nhận hết lịch sử.
- Kiểm chứng gần nhất: 56 unittest, JavaScript syntax và Edge browser smoke đạt. Thử hội thoại mới trên điện thoại ghi được 0 màn hình, dừng tại xác minh nhóm/ô chat. Chưa kiểm chứng đầy đủ quét 3 màn hình, phục hồi mất USB giữa chuyển trang trong nhóm mới, điểm cuối lịch sử hay độ thiếu/trùng một ngày thật.
- Tiếp theo: mở Start.cmd, đọc đủ tài liệu, dùng key/checkpoint cục bộ đang có. Xác minh đúng hội thoại, thử 1 rồi 3 màn hình, đối chiếu tệp/ngày/giờ/chú thích và nhóm ảnh. Thử pause, rút cáp trước/sau Lưu và quét tiếp trước khi mở rộng. Lấy tin chữ riêng và ghép theo thời gian chưa hoàn thiện; hiện giữ ngữ cảnh quanh ảnh. Chưa mở quét cả năm.

### Tiếp tục hoàn thiện chức năng lấy ảnh

- UI có Phạm vi hội thoại: thử 1 màn hình, thử 3 màn hình, hoặc liên tục về tin cũ; nút Lấy ảnh từ hội thoại / Lấy tiếp tìm lại phiên dở cùng nhóm sau khi mở lại app. Nếu có nhiều phiên, yêu cầu chọn đúng phiên. Không cần đọc lại nguồn qua ADB chỉ để nối phiên cũ.
- Tạm dừng được kiểm tra giữa từng tệp và khi dò ranh nhóm trang. Tệp đang Lưu được hoàn tất trong nhật ký; mốc màn hình chưa hoàn tất không tăng. UI đếm riêng pending_files. Khi nối, dùng lại tệp đã lưu và hoàn tất mốc, không bấm Lưu lại chỉ vì người dùng tạm dừng.
- Mốc ngày được lưu cùng transaction của màn hình trong exports tiền tố date-anchor/, kể cả màn hình không có ảnh. Ảnh mới giữ date_resolution gồm lịch điện thoại đã chụp tại lúc lấy, mốc truy ngược, ngày ngữ cảnh và nguồn quy đổi. Cải thiện nguồn quy đổi không làm tải lại cùng tệp nếu ngày/giờ/người gửi/chú thích/nhãn gốc vẫn khớp; ngày thay đổi vẫn bị chặn.
- Thử thật mới đã ghi 1 màn hình, 2 tệp đủ ngày/giờ; tệp thứ ba đã lưu trong nhật ký. Lần tiếp theo dừng ở bước quay lại ảnh cuối sau khi đã thấy ranh thời gian. Đã bỏ cử chỉ quay lại thừa, đóng trình xem qua nút home đã xác minh; đang thử lại cùng phiên để dùng lại tệp dở. Không đặt lại dữ liệu hoặc mốc.
- Kiểm tra mã mới: 63 unittest đạt, node --check web/app.js đạt, Edge browser smoke đạt. Bổ sung hồi quy pause giữa cặp ảnh, pending_files, nối cùng run, mở lại giao diện chọn lại đúng key, bảo toàn mốc ngày qua màn hình chữ, nguồn ngày quy đổi và không quay lại ảnh cuối thừa. Vẫn cần đo mất cáp vật lý có kiểm soát và độ thiếu/trùng trên một ngày thật.

### Kết quả kiểm chứng và bật lấy liên tục

- Sau sửa đã vượt qua 3 màn hình: 4 ảnh, 4 bản nháp, đủ giờ/chú thích; ngày được truy ngược từ nhãn thứ và còn cần đối chiếu. Tạm dừng thực tế dừng worker không báo lỗi, giữ mốc 3 màn hình/4 ảnh, không còn tệp chờ.
- Thử ngắt/kết nối lại transport bằng adb reconnect khi worker đã dừng. Thiết bị chưa hiện lại sau thời gian chờ; khởi động lại riêng ADB server trên PC khôi phục kết nối. Không thao tác cuộc gọi, không sửa dữ liệu Zalo. Đây là thử transport phần mềm, chưa thay phép rút cáp vật lý trong lúc đang Lưu.
- Bật lại cùng key/run với chế độ liên tục, không giới hạn bước. Sau khôi phục ADB đã ghi màn hình thứ 4: vẫn 4 ảnh, tổng 5 lần nhận ra ảnh trong phần chồng lấp để dùng lại, không tạo thêm bản nháp cho các lần này. Cả 4 tệp đối chiếu SHA-256 đạt, đủ giờ/chú thích/nhãn gửi gốc, đều đã yêu cầu HD; không khẳng định là tệp gốc người gửi. Không có ảnh chụp thay tệp trong lượt mới.
- Edge kiểm tra ứng dụng thật thấy điều khiển mới, tiến độ chạy và nút dừng hoạt động, không có lỗi JavaScript; không đưa ảnh hoặc nội dung khách lên repo. Mã và tài liệu được đồng bộ về main sau 63 unittest, kiểm tra cú pháp JavaScript và Edge smoke đạt.
- Ở lần bàn giao bộ quét trước khảo sát Bulk Import, ứng dụng đã chạy nền lấy tiếp về tin cũ trong đúng nhóm. Mất kết nối, lệch mốc, ảnh không xác minh được hoặc không cuộn thêm được sẽ dừng giữ mốc; chưa xác nhận điểm cuối toàn bộ lịch sử, độ đầy đủ cả ngày hay tin chữ riêng/ghép thời gian tự động. Ngày truy ngược và nhóm cùng phút vẫn là nháp có độ không chắc chắn.

### Bulk Import · khảo sát giai đoạn 1

- Đọc mã hiện tại, tạm dừng bằng API sẵn có ở 11 màn hình/6 vị trí ảnh, không tệp chờ; sao lưu DB và fingerprint từng bảng trước khảo sát. Không thay bộ quét, schema, chức năng hoặc checkpoint. Báo cáo kết quả, phương pháp, nguồn chính thức và giới hạn ở [docs/BULK_IMPORT_RESEARCH.md](docs/BULK_IMPORT_RESEARCH.md).
- Chỉ khảo sát 6 URI có nhật ký cohort thuộc run của nhóm được cho phép. 6 bản xuất tương ứng 4 nội dung byte khác nhau, tổng 2,26 MB; giữ riêng lần xuất hiện, không coi trùng byte là cùng tin. Tất cả owner Zalo, Pictures/Zalo, JPEG, đã yêu cầu HD. Không liệt kê toàn MediaStore hay đọc cache các nhóm khác.
- Đo: content read từng URI tổng 7,196 giây; adb pull 6 đường dẫn tổng 0,247 giây; tar đúng allowlist trung vị 0,249 giây qua 3 lượt, khoảng 9,1 MB/s. Đối chiếu SHA-256 từng tệp đạt. Đây là mẫu nhỏ đã có sẵn, không phải tốc độ lấy cả năm.
- Tên dạng IMG_YYYYMMDD_HHMMSS và date_added của 6/6 mẫu gần lúc bấm Lưu; datetaken rỗng/0, không thấy ngày EXIF được kiểm tra. Không dùng tên, mtime hoặc ngày thêm MediaStore làm thời gian gửi. Không có ánh xạ nhóm/tin từ metadata công khai đã khảo sát.
- Android 16/API 36: probe thư mục Android/data của Zalo, cache và files/Zalo đạt dưới shell; chưa khảo sát nội dung vì chưa biết tệp thuộc nhóm. DB nội bộ bị Permission denied, dừng đường này. Không root, run-as, sửa APK hoặc đi vòng bảo vệ.
- DCT-pHash nghiên cứu: thumbnail do app sinh khớp hash ảnh đầy đủ trong mẫu; crop cả ô tin gộp cho 3/4 nội dung có ứng viên sai gần hơn và 1/4 hòa. Không tự ghép. Cần tách đúng thumbnail và hiệu chỉnh trên thiết kế gần giống; chưa có ngưỡng sản xuất.
- Thử UI chọn nhiều chưa xác minh được: hierarchy lỗi sau nhấn giữ; đường toolbar cũ không dẫn tới media. Đã thoát các bước thử, xác minh lại đúng nhóm và nguồn ảnh còn hiện; không bấm Lưu loạt hoặc thay dữ liệu Zalo. Chưa thử cold-cache/offline, chưa kiểm chứng export PC riêng nhóm hoặc khả năng lấy lại HD đã hết hạn.
- Kết luận: Hybrid đáng thử với manifest đúng phạm vi → copy thô → chỉ mục tin riêng → ứng viên đối chiếu → tải bù. Chưa xây dựng importer hoặc chọn schema. Không dùng scan(files=False) làm quét chỉ mục vì đường đó tạo crop/bản nháp và dịch mốc. Mốc copy/chỉ mục/tải bù cần độc lập với các phiên hiện có.
- Bằng chứng thật ở `%LOCALAPPDATA%\ZaloGalaxy\device-local\bulk-research`, ngoài Git; dùng sample-manifest.json để thử lại đúng tệp. Kiểm tra hồi quy 63 unittest, JS syntax và Edge smoke đạt. Worker giữ tạm dừng sau khảo sát; bước tiếp theo là kiểm chứng chọn nhiều, độ phủ nguồn đúng nhóm và thumbnail trước khi đổi kiến trúc.
- Đối chiếu cuối: fingerprint của toàn bộ hàng trong 5 bảng runs/frames/orders/observations/exports không đổi so với lúc tạm dừng; SQLite quick_check đạt. Không phát sinh mốc hoặc sửa dữ liệu kho do khảo sát.
