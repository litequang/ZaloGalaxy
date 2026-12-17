# Khảo sát Bulk Import · Giai đoạn 1 · 17/12/2026

## Bổ sung: thư mục theo nhóm và JPEG XL

Sau khi chủ máy chỉ dẫn cách chia thư mục, đã khảo sát **cấu trúc và metadata hệ thống tệp**, không chép hàng loạt nội dung các nhóm. Có nhánh `Android/data/com.zing.zalo/files/zalo/picture/group/group_<mã số>`: thấy 359 thư mục con theo mẫu này. Lượt metadata đầy đủ trước phép thử ảnh trắng đọc được 44.245 tệp; không dùng con số này làm tổng ảnh của nhóm sản xuất. Tên thư mục không chứa tiêu đề nhóm đã cho phép.

Phép dò `find ... -exec stat ... {} +` ban đầu bị lỗi chia lô và chỉ trả 12.810 tệp, nên kết quả đó không đầy đủ. Chuyển sang `find ... -print0 | xargs -0 -n 100 stat ...` cho lượt hoàn tất không lỗi. Không được bỏ qua mã thoát/stderr khi lập manifest.

Đã xác minh lại đúng hội thoại sản xuất, mở ảnh khác từ bounds thực tế và yêu cầu HD. Một tệp có thời điểm truy cập thay đổi ở một thư mục con; đây mới là **ứng viên ánh xạ**, chưa đủ chứng minh cả nhánh thuộc nhóm. Chép riêng tệp ứng viên được phép kiểm tra: 188.572 byte, JPEG XL dạng codestream, đọc được 1074×2340 pixel sau khi cài bộ đọc nghiên cứu. Pillow mặc định chưa nhận tệp này không có nghĩa tệp bị mã hóa hoặc không phải ảnh. Môi trường cục bộ đã cài `pillow-jxl-plugin==1.3.8`; chưa thêm dependency này vào ứng dụng. [Plugin được tài liệu Pillow liệt kê](https://pillow.readthedocs.io/en/stable/handbook/third-party-plugins.html), [mã nguồn và cách đăng ký bộ đọc](https://github.com/Isotr0py/pillow-jpegxl-plugin).

Chủ máy cho phép gửi một ảnh trắng vào **một nhóm thử được chỉ định riêng**. Đã tạo PNG trắng 1280×720, đưa vào thư mục thử riêng trên điện thoại và mở màn hình chọn nơi gửi. Chưa bấm Gửi; chủ máy báo đã gửi thay nên ngừng toàn bộ thao tác gửi, tránh gửi trùng. Lượt metadata sau đó có 1 tệp mới và 2 tệp đổi size/mtime ở 2 thư mục. Kiểm tra cục bộ cho thấy cả ba không đạt tiêu chí ảnh trắng; chưa thể gán chúng cho ảnh thử hoặc kết luận mã thư mục của nhóm thử. Không lấy thư mục nhóm thử làm thư mục sản xuất.

Trong lúc chuyển về danh sách hội thoại để tìm nhóm thử, `uiautomator dump` bắt đầu thoát mã 137; ADB vẫn kết nối và đọc metadata được. Chưa xác minh được màn hình nhóm thử nên không điều hướng bằng tọa độ đoán, không chép nguyên nhánh ứng viên. Toàn bộ ảnh, manifest, đường dẫn và dấu nguồn chỉ ở `device-local/bulk-research` và `device-local/bulk-white-test`, ngoài Git. Chưa thay schema hoặc bộ quét. Bước tiếp: khôi phục khả năng đọc UI, xác minh ảnh thử/thư mục bằng nguồn chắc chắn, rồi thử copy giới hạn trong đúng nhánh đã chứng minh, bảo toàn JXL thô và tạo bản xem riêng.

Bulk copy **khả thi và nhanh với ảnh đã được Zalo xuất ra vùng có thể đọc**, nhưng chưa có đường đã kiểm chứng để lấy toàn bộ ảnh HD hơn một năm kèm mã tin nhắn mà không đi qua giao diện. Điểm khó là xác định đúng phạm vi nhóm, tìm ảnh chưa xuất và liên kết về tin gửi; tốc độ USB không phải nút thắt chính trong mẫu.

Chưa thay kiến trúc, schema, bộ quét hoặc cách nhập hiện tại. Báo cáo này phân biệt kết quả đo, tài liệu chính thức và phương án cần kiểm chứng tiếp.

## Bảo toàn và phạm vi mẫu

- Đọc PROJECT_MAP.md, AGENTS.md, README.md, docs/CODEX_PC.md và các đường đọc/lưu tại android.py, zalo_export.py, archive.py, photo_walk.py trước khi thử.
- Tạm dừng worker bằng cơ chế hiện có, chờ dừng ở mốc 11 màn hình/6 vị trí ảnh, không còn tệp chờ ghi. Sao lưu SQLite và lưu fingerprint từng bảng trước khảo sát. Không đặt lại run/checkpoint.
- Chọn **6 URI đã có trong nhật ký cohort của các run có đúng tên nhóm được cho phép**. Không truy vấn toàn bộ MediaStore hoặc sao chép cả thư mục Zalo. Mẫu gồm 6 bản tệp, nhưng chỉ **4 nội dung byte khác nhau**. Chưa suy ra bản trùng byte là cùng một tin nhắn.
- Thiết bị thử: Android 16/API 36; Zalo 26.12.01, target SDK 37; ADB shell UID 2000. Đây là quan sát trên máy này, không bảo đảm giống các máy Android khác.
- Manifest chứa URI, tên thật, đường dẫn, nhãn tin, hash, ảnh mẫu và kết quả chi tiết chỉ ở `%LOCALAPPDATA%\ZaloGalaxy\device-local\bulk-research`, ngoài Git. Báo cáo công khai chỉ chứa cấu trúc và số liệu tổng hợp.

## Các nguồn lưu trữ

| Nguồn | Quan sát trên thiết bị | Khả năng dùng cho bulk |
|---|---|---|
| MediaStore, URI ảnh đã xác minh | Đọc được 6/6; owner là Zalo, `relative_path=Pictures/Zalo/`, MIME JPEG | Có thể lấy lại trực tiếp, không mở ảnh hoặc bấm Lưu nữa |
| Tệp công khai qua đường dẫn chính xác | `adb pull` và luồng `tar` đọc được đúng các tệp trong allowlist | Khả thi; giữ kiểm tra hash/size cho từng tệp |
| `Pictures/Zalo`, `DCIM/Zalo`, `Download/Zalo` | Các thư mục tồn tại và probe quyền đọc/traverse đạt; mẫu chỉ chứng minh Pictures/Zalo | Không được coi cả thư mục là dữ liệu của nhóm này |
| `Android/data/com.zing.zalo`, `cache`, `files`, `files/Zalo` | Probe thư mục đạt dưới ADB shell | Chưa biết có ảnh HD/thumbnail nào thuộc nhóm. Không liệt kê hoặc đọc hàng loạt nội dung cache dùng chung |
| `Android/media/com.zing.zalo` | Không xác nhận được thư mục khả dụng | Chưa có nguồn cho phương án này |
| `/data/user/0/com.zing.zalo` | Bị từ chối quyền | Không đọc DB/cache nội bộ; không root, run-as, sửa APK hoặc đi vòng bảo vệ |

Android phân biệt vùng riêng của ứng dụng và vùng media dùng chung; hạn chế áp cho ứng dụng thông thường không đồng nghĩa với quyền ADB shell trên mọi máy. Quyền đọc thư mục ngoài vừa probe **không chứng minh** quyền đọc mọi tệp con hoặc quyền biết tệp thuộc nhóm nào. [Tài liệu lưu trữ riêng của Android](https://developer.android.com/training/data-storage/app-specific), [media dùng chung](https://developer.android.com/training/data-storage/shared/media).

## Tệp, chất lượng và thời gian

| Thuộc tính mẫu | Kết quả và cách hiểu |
|---|---|
| Tệp thật | 6/6 khớp SHA-256 với tệp bộ quét đã lưu; tổng 2.263.121 byte |
| Chất lượng | Cả 6 có dấu đã yêu cầu HD; chiều rộng 1041–1498 px, chiều cao 1085–1303 px. Không suy chất lượng chỉ từ tên/kích thước, chưa có tệp người gửi để đối chiếu |
| Tên tệp | Cả 6 theo dạng `IMG_YYYYMMDD_HHMMSS.jpg`; thời gian trong tên gần ý định Lưu trên điện thoại trong 10 giây ở 6/6 mẫu |
| `date_added` | 6/6 gần epoch bấm Lưu trong 10 giây; đây là mốc thêm vào MediaStore của bản xuất |
| `date_modified` | Có ở 6/6, trùng date_added ở 5/6; không dùng làm thời gian gửi |
| `datetaken`, EXIF | datetaken không có giá trị khác 0 ở cả 6; không thấy các tag ngày EXIF được kiểm tra trong mẫu |
| Mã nhóm/tin/album | Không có bằng chứng ánh xạ từ những cột MediaStore đã khảo sát. `_id`, bucket, owner và tên tệp không thay thế mã tin nhắn |

`DATE_ADDED` là thời điểm thêm media; `DATE_MODIFIED` phản ánh mtime; `DATE_TAKEN` lấy từ metadata ghi hình và có đơn vị mili giây, khác hai cột giây. Owner có thể thiếu hoặc bị giới hạn khả kiến trên Android mới. [Định nghĩa MediaColumns](https://developer.android.com/reference/android/provider/MediaStore.MediaColumns).

Phải giữ riêng `sent_at_raw/sent_at_resolved`, `save_intent_at`, `media_added_at`, `file_modified_at`, `name_time_candidate` và `imported_at`, kèm đơn vị/múi giờ/nguồn suy ra. Trong mẫu, tên file khớp lúc xuất, **không khớp ngày gửi đang truy ngược**; các ngày gửi đó còn là giá trị suy ra. Tên theo lịch và mtime không được dùng để khẳng định ngày gửi hoặc thời điểm tạo nội dung ban đầu. File btime chưa được khảo sát.

**Phân loại khả dụng:** cả 6 tệp xuất đã có sẵn và sao chép được khi không mở trình xem. Chưa xác định ảnh khác chỉ có preview, có HD trong cache riêng hay buộc tải Internet. Không dùng việc thấy thumbnail, nút HD, kích thước nhỏ hoặc không thấy tệp công khai để kết luận cache miss. Chưa thử cold-cache/offline hoặc chặn mạng; không xóa cache để tạo mẫu thử.

## Tốc độ sao chép đã đo

| Phương thức, cùng 6 bản tệp | Thời gian |
|---|---:|
| 6 lần `content read` URI chính xác | Tổng 7,196 giây, khoảng 1,16–1,22 giây/lần |
| 6 lần `adb pull` đường dẫn chính xác | Tổng 0,247 giây |
| Một luồng tar chỉ gồm allowlist, 3 lượt | 0,234 / 0,249 / 0,266 giây |

Luồng tar trung vị khoảng **9,1 MB/s** tính theo byte tệp; cả 3 lượt kiểm tra đủ 6 thành viên và hash từng tệp đạt. Đọc lặp mẫu nhỏ, đã có sẵn, có thể hưởng cache; đây không phải benchmark một năm, bộ nhớ lạnh hoặc ảnh 10–20 MB. Metadata/khám phá nguồn/tải Internet và quét tin chưa nằm trong số này. Trong mẫu, pull từng tệp nhanh tương đương tar; chưa có lý do buộc chọn tar làm kiến trúc.

Luồng nhị phân phải được Python giữ nguyên byte. Với tar, dùng `-C /` và đường dẫn tương đối từ allowlist để tránh cảnh báo bỏ dấu `/` làm lẫn đầu luồng; không trích xuất tùy ý đường dẫn trong tar. Không dùng wildcard hoặc sao chép cả thư mục, không bỏ qua lỗi chỉ để đọc được archive.

## pHash và liên kết ảnh–tin

Đã thử DCT hash 64 bit bằng mã nghiên cứu cục bộ: grayscale 32×32, DCT thấp 8×8, median bỏ hệ số DC để lập bit. Đây là phép thử ý tưởng, chưa là thư viện/thuật toán đã chuẩn hóa trong app. pHash mô tả độ giống nội dung hình, không cung cấp danh tính tin nhắn. [Tài liệu pHash](https://www.phash.org/docs/howto.html).

- Thumbnail do **ZaloGalaxy tự tạo** so với tệp đầy đủ: khoảng cách Hamming 0 ở 6/6. Chỉ chứng minh chịu được phép thu nhỏ/nén này, không phải thumbnail cache Zalo.
- Với 4 nội dung byte khác nhau, khoảng cách giữa các ảnh đầy đủ là 26–38 bit trong mẫu.
- Crop theo **bounds cả ô tin gộp Android**, vốn có chữ/viền/khoảng trắng và có thể bị cắt, so với ảnh đầy đủ: khoảng cách đúng 28–38 bit. Trong 4 nguồn khác nhau, 3 nguồn có ứng viên sai gần hơn; 1 nguồn hòa ở khoảng cách nhỏ nhất. Không có trường hợp ghép duy nhất đúng để tự chấp nhận.
- Vì vậy cần tách đúng vùng thumbnail, chuẩn hóa tỷ lệ/viền/EXIF và kiểm chứng trên thiết kế gần giống trước khi đưa pHash vào ghép. Giữ các ứng viên, khoảng cách và độ chênh so với ứng viên thứ hai. Giai đoạn này **không tự ghép bằng pHash**, không đặt ngưỡng chấp nhận từ 4 nội dung.
- SHA-256 có thể gom byte để tiết kiệm tệp; pHash dùng tìm ứng viên. Cả hai không được gộp các lần gửi độc lập. Mẫu 6 bản/4 nội dung cho thấy phải giữ riêng nguồn và lần xuất hiện.

## Xuất dữ liệu chính thức

Zalo Help mô tả Lưu về máy từ kho media của trò chuyện và các cơ chế sao lưu/khôi phục. Tài liệu sao lưu ảnh Google Drive nêu phạm vi kiểm tra 120 ngày và các loại trừ; tài liệu khác giới thiệu zCloud. Không suy các cơ chế này thành gói xuất riêng nhóm có đủ ảnh một năm và bảng tin máy đọc được. [Lưu media chính thức](https://help.zalo.me/huong-dan/chuyen-muc/nhan-tin-va-goi/nhan-tin/tai-ve-may-luu-my-documents-cac-anh-video-file-quan-trong-tren-zalo/), [phạm vi sao lưu](https://help.zalo.me/huong-dan/chuyen-muc/quan-ly-tai-khoan-zalo/sao-luu-va-khoi-phuc/chi-tiet-ve-cac-du-lieu-duoc-zalo-sao-luu/).

Chưa tìm được tài liệu chính thức xác nhận định dạng export Android riêng nhóm có thể nhập trực tiếp vào ZaloGalaxy. Chức năng Xuất dữ liệu Zalo PC cần kiểm tra trên phiên bản thực tế và dữ liệu vốn có trên PC; không giả định nó chứa đầy đủ lịch sử Android. Không chạy export toàn tài khoản hoặc bật sao lưu/zCloud vì sẽ mở rộng phạm vi sang các nhóm khác. [Hướng dẫn chuyển dữ liệu lên zCloud](https://help.zalo.me/huong-dan/chuyen-muc/dich-vu-nang-cao/giai-dap-ve-zcloud/thiet-lap-va-chuyen-du-lieu-zalo-cu-len-zcloud/).

**Thử UI chọn/lưu nhiều:** đã xác minh nhóm và thử nhấn giữ ô ảnh có bounds thực tế. Sau nhấn giữ, uiautomator không trả được hierarchy hợp lệ, nên không bấm lựa chọn nào; Back khôi phục đúng cây chat ban đầu. Thử đường toolbar từng dùng trước đây không thấy entry media mong đợi và xuất hiện thanh tìm kiếm; đã thoát bằng nút `btn_search_back` đọc từ UI, xác minh lại đúng nhóm và ô ảnh nguồn còn hiện. Không bấm Lưu, không xuất loạt ảnh, không điều hướng sang nhóm khác. Chưa đủ chứng cứ kết luận phiên bản này có hay không có tải nhiều; cần chủ máy mở đúng kho media/chế độ chọn để khảo sát điều khiển thực tế. Không thêm tọa độ đoán hoặc sửa bộ quét để vượt bước nhận diện.

## Hybrid Import đề xuất để kiểm chứng, chưa triển khai

1. Lập manifest nguồn được phép: URI/đường dẫn chính xác, dấu nguồn nhóm, size, chất lượng đã biết, các mốc thời gian riêng. Chưa rõ nhóm thì không đọc nội dung để dò hàng loạt.
2. Sao chép các tệp trong manifest vào kho thô độc lập, ghi `.part`, xác minh size/hash rồi mới ghi nhận hoàn tất. Lưu phiên copy riêng; không dùng lại hoặc dịch chuyển checkpoint quét hiện có. File thay đổi/mất quyền thì giữ trạng thái chờ đối chiếu.
3. Quét chỉ mục hội thoại riêng: giữ XML/node, chữ gốc, nhãn ngày/giờ, bounds và bằng chứng thứ tự, chưa mở từng ảnh. Chưa có chế độ này; **không gọi `scan(files=False)` để giả làm quét chỉ mục**, vì đường đó hiện tạo crop/bản nháp và thay mốc.
4. Liên kết chắc chắn bằng nhật ký nguồn đã xác minh trước; pHash chỉ lập ứng viên khi đã tách đúng thumbnail. Không đủ bằng chứng hoặc nhiều tin dùng cùng ảnh thì giữ chưa ghép.
5. Chỉ đưa ảnh thiếu hoặc chất lượng chưa đủ vào hàng đợi dùng bộ tải UI hiện tại; giữ nguyên bản thấp và bản tốt hơn, không ghi đè dữ liệu thô. Cần kiểm chứng số lượng/thứ tự nhóm ảnh và nguồn thời gian của từng ảnh.
6. Sau mất USB, xác minh lại nguồn/thiết bị/volume và từng mục manifest. MediaStore `_id` một mình không đủ danh tính bền vững. Tiến độ copy, chỉ mục tin và tải bù phải nối độc lập, không đặt lại kho để chữa lỗi.

Khả thi cao cho copy nguồn đã biết và tải bù; chưa đủ chứng cứ cho việc khai thác cache chung theo nhóm, xuất chính thức đầy đủ, hay tự ghép thumbnail. Nên kiểm chứng tiếp các điểm này trước khi chọn schema hoặc đổi workflow chính.

## Dự kiến tốc độ và việc cần đo tiếp

`T_hybrid ≈ T_chỉ_mục + byte_đã_có / tốc_độ_copy + số_ảnh_thiếu × T_UI + T_đối_chiếu`.

Ví dụ **giả định**, không phải dự báo thiết bị: 5.000 ảnh, 80% đã có nguồn đúng nhóm, 45 giây/lượt tải UI. Phần mở/lưu giảm từ 62,5 giờ xuống 12,5 giờ; còn cộng thời gian quét chỉ mục, copy và đối chiếu. Tỷ lệ 80% và 45 giây chưa được đo đại diện; nếu không có nguồn ảnh sẵn được gắn đúng nhóm thì lợi ích này không xuất hiện. Với 2 GB đã sẵn, phép ngoại suy thuần copy ở 9,1 MB/s khoảng 3,7 phút, chưa tính giới hạn/chi phí nêu trên.

Tiếp theo cần đo độ phủ ảnh sẵn của một khoảng nhỏ đúng nhóm; thử chọn/lưu nhiều ảnh qua UI; mẫu chưa mở/thiếu HD khi online và offline có kiểm soát; tách thumbnail đúng và các cặp thiết kế gần giống; xác minh export PC có lựa chọn riêng nhóm và hợp đồng thời gian/tin/album. Đo precision/recall, byte, số lượt UI và thời gian đầy đủ trước khi nâng phạm vi. Chưa chọn hoặc triển khai kiến trúc Bulk Import trong giai đoạn này.

## Bàn giao bằng chứng cục bộ

Trong `device-local/bulk-research` có: `archive-before.sqlite`, `archive-baseline.json`, `sample-manifest.json`, `sample-aggregate.json`, `transfer-benchmark.json`, `time-semantics.json`, `phash-research.json`, `phash-unique-results.json`, `multi-select-attempt.json` và tệp mẫu. Dùng manifest để lặp phép đo đúng URI/đường dẫn đã xác minh; không thay nó bằng tìm tất cả tệp Zalo. Các tài liệu và script của repo không chứa giá trị thực từ manifest.

Kiểm tra bảo toàn sau khảo sát: fingerprint của toàn bộ hàng trong cả 5 bảng `runs`, `frames`, `orders`, `observations`, `exports` khớp trước khảo sát; SQLite quick_check đạt. Worker đã dừng không lỗi, vẫn 11 màn hình/6 vị trí ảnh, không tệp chờ. Đây là đối chiếu dữ liệu thực cục bộ; không công bố giá trị fingerprint.

Kiểm tra hồi quy: 63 unittest, `node --check web/app.js` và Edge browser smoke đạt. Chỉ cập nhật báo cáo/PROJECT_MAP.md; worker giữ tạm dừng để bảo toàn mốc khảo sát. Không triển khai importer, không đổi schema, không ghi lại ngày hoặc sửa các bản nháp đã lấy.
