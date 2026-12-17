# Khảo sát Bulk Import · Giai đoạn 1 · 17/12/2026

## Chép toàn nhánh theo yêu cầu chủ máy

**Kết quả thực tế:** chép và xác minh đủ **10.690/10.690 nguồn, 1.485.911.454 byte**. Lượt toàn bộ dùng lại 100 nguồn từ phép thử, chép mới 10.590, mất **244,60 giây** gồm hash điện thoại, hash cục bộ, ghi nhật ký bền vững và audit cuối. Tốc độ hữu hiệu tính toàn bộ byte nguồn khoảng 6,07 MB/s; có 100 nguồn dùng lại và cache nóng nên không gọi đây là tốc độ tải Internet hay benchmark lạnh. Lưu 9.836 blob khác nhau/1.362.281.102 byte; giữ đủ từng nguồn dù trùng byte. Audit toàn bộ hash cục bộ đạt, 10.690 trạng thái complete, SQLite quick_check đạt. Kiểm kê lại đúng nhánh sau copy vẫn 10.690 nguồn, không tệp phát sinh/mất/đổi size hoặc mtime.

`bulk_transfer.py` bổ sung đường copy toàn manifest đã xác minh, không đổi bộ quét hoặc kho chính. Lưu tại `%LOCALAPPDATA%\ZaloGalaxy\bulk\production-cache`: `raw/<sha256>.<đuôi>` giữ nguyên byte, `transfer.sqlite` schema 1 ghi từng nguồn và trạng thái, `snapshots` giữ manifest, `progress.json` ghi tiến độ, `audit.json` được ghi khi hoàn tất. Không có dữ liệu này trong Git. Các nguồn trùng byte vẫn có bản ghi riêng, chưa có danh tính tin nhắn hoặc thứ tự album từ cache.

Snapshot nguồn được làm mới chỉ trong đúng thư mục đã có hai bằng chứng đối chiếu UI, khớp thiết bị. Trước copy cần xác minh lại đúng hội thoại. Không dùng wildcard, không đọc nội dung các thư mục nhóm bên cạnh. Mặc định mỗi lô 100 tệp, tự tách thêm để tránh giới hạn dòng lệnh Windows. Luồng `adb exec-out tar` chỉ nhận các đường dẫn đã kiểm tra; không trích xuất đường dẫn tùy ý từ archive. Mỗi tệp ghi `.part`, fsync, hash rồi ghi nhật ký; sau lô so SHA-256 và stat nguồn trước khi đánh dấu hoàn tất. Không giải mã/chuyển định dạng trong đường copy nhanh.

Đã thử thực tế lô 100, tạm dừng rồi nối. Đường thử `shell -T` nhận stdin từng gây sai byte một tệp; hash chặn trước khi hoàn tất. Đã giữ blob và bản ghi lần lỗi riêng, chép lại bằng đường `exec-out` với allowlist trực tiếp rồi đối chiếu đủ 100. Không dùng lại byte sai. Mất luồng giữa tệp được kiểm thử giả lập: tệp hoàn tất được giữ, phần dở chưa tính xong, chạy tiếp chỉ chép nguồn thiếu. Chưa thay thế phép rút cáp vật lý giữa lô trên thiết bị.

Lệnh dưới nối cùng kho, không tải lại các tệp đã xác minh; vẫn đọc hash nguồn để kiểm tra. `--refresh` lập snapshot mới của cùng nhánh, giữ phiên bản cũ. Muốn dừng, tạo tệp `pause.request` trong thư mục đích; xóa đúng cờ này trước khi nối. Không chạy đồng thời worker quét UI.

```powershell
$zgBulkRoot = Join-Path $env:LOCALAPPDATA 'ZaloGalaxy\bulk\production-cache'
.\.venv\Scripts\python.exe bulk_transfer.py --manifest (Join-Path $zgBulkRoot 'full-manifest.json') --destination $zgBulkRoot --all
```

Đây là toàn bộ **tệp đang có trong nhánh cache được xác minh**, chưa chứng minh toàn bộ ảnh hơn một năm, mọi bản HD hoặc ảnh đã hết hạn/chưa tải. `mtime` là mốc hệ thống tệp, không phải ngày gửi. Tất cả mục mới giữ `sent_at=''`, `quality=cache-unverified`; chỉ mục ngày/tin và đối chiếu ảnh vẫn là bước riêng, chưa tự ghép khi chưa đủ bằng chứng.

Kiểm chứng mã: 78 unittest, JavaScript syntax và Edge smoke đạt. Giữ nguyên toàn bộ hàng của 5 bảng kho chính so với bản sao trước nghiên cứu; quick_check kho chính đạt. Bổ sung `.jxl` vào gitignore. Chỉ mã, fixture giả lập và số liệu tổng hợp được đồng bộ GitHub. Kết quả chi tiết ở `first-batch-result.json`, `audit.json`, `final-source-comparison.json`, `final-source-snapshot.json` và `archive-preservation.json` trong kho thô cục bộ.

## Kết quả mẫu trước khi chép toàn nhánh: thư mục theo nhóm và JPEG XL

Sau khi chủ máy chỉ dẫn cách chia thư mục, đã khảo sát **cấu trúc và metadata hệ thống tệp**, không chép hàng loạt nội dung các nhóm. Có nhánh `Android/data/com.zing.zalo/files/zalo/picture/group/group_<mã số>`: thấy 359 thư mục con theo mẫu này. Lượt metadata đầy đủ trước phép thử ảnh trắng đọc được 44.245 tệp; không dùng con số này làm tổng ảnh của nhóm sản xuất. Tên thư mục không chứa tiêu đề nhóm đã cho phép.

Phép dò `find ... -exec stat ... {} +` ban đầu bị lỗi chia lô và chỉ trả 12.810 tệp, nên kết quả đó không đầy đủ. Chuyển sang `find ... -print0 | xargs -0 -n 100 stat ...` cho lượt hoàn tất không lỗi. Không được bỏ qua mã thoát/stderr khi lập manifest.

Một nhánh ứng viên ban đầu được tìm bằng thay đổi atime, nhưng **không dùng nhánh này để copy loạt** vì chưa đối chiếu nội dung với ảnh từ UI. Một tệp mẫu đọc được sau khi bổ sung bộ đọc JPEG XL; Pillow mặc định chưa nhận tệp không có nghĩa tệp bị mã hóa. Môi trường cục bộ đã cài `pillow-jxl-plugin==1.3.8`, nằm trong requirements khảo sát riêng. [Plugin được tài liệu Pillow liệt kê](https://pillow.readthedocs.io/en/stable/handbook/third-party-plugins.html), [mã nguồn và cách đăng ký bộ đọc](https://github.com/Isotr0py/pillow-jpegxl-plugin).

Chủ máy cho phép gửi ảnh trắng; đã tạo PNG trắng 1280×720 trong thư mục thử riêng và mở nơi chọn người nhận. Chủ máy báo đã gửi thay nên AI không bấm Gửi. Cách viết tên trong yêu cầu khác tên đã lưu một ký tự; đối chiếu lại xác nhận đây chính là nhóm sản xuất được phép, không phải nhóm khác. Đã vào đúng hội thoại bằng tên lưu cục bộ, mở ảnh mới và kiểm tra tệp Zalo xuất: 1280×720, 6.158 byte, ảnh trắng. Việc mở/yêu cầu HD cho ảnh này không tạo thay đổi mới trong nhánh group. Ba thay đổi tệp thấy ngay sau thông báo gửi không khớp ảnh trắng; không lấy chúng làm bằng chứng ánh xạ.

`uiautomator dump` lỗi 137 do `IllegalArgumentException: Illegal character (U+0)` trong bộ xuất XML. Đã dựng helper riêng bằng JDK/D8 và quyền UiAutomation của ADB hiện có, không cài/sửa APK hay đọc DB riêng. Helper thay ký tự bị cấm bằng U+FFFD khi xuất XML, giữ nguyên mã UTF-16 gốc bằng thuộc tính base64 và ghi số ký tự lỗi. Chỉ chế độ tìm kiếm tường minh mới nhập vào hai resource-id ô tìm kiếm Zalo đã khảo sát; không nhập ô chat. Cách kết nối dựa trên [DumpCommand của AOSP](https://android.googlesource.com/platform/frameworks/base/+/2940697c9c7d6edecc9ce1d14d9945d92139bf4e/cmds/uiautomator/cmds/uiautomator/src/com/android/commands/uiautomator/DumpCommand.java); D8 lấy từ [nguồn phát hành Google](https://r8.googlesource.com/r8). Công cụ riêng kiểm tra hash nguồn/bundle trước khi chạy; chưa thay đường đọc của worker.

Theo dõi `inotifyd` chỉ lấy sự kiện đường dẫn, có phép đọc kiểm chuẩn trên tệp mẫu, không đọc nội dung hàng loạt. Khi lướt pager trong nhóm đã xác minh, Zalo đọc hai JXL cùng một nhánh nhưng đó là ảnh **tải trước**: không khớp ngay ảnh đang nhìn. Đã lướt tiếp với chỉ số pager thật, lưu hai ảnh đối chiếu có nhật ký riêng, xác minh owner/thư mục MediaStore và so pixel cục bộ. Hai cặp khớp kích thước lần lượt 1483×1297 và 1476×1303; sai số tuyệt đối trung bình trên ảnh thu nhỏ 256×256 là 0,840 và 0,698/255. Không dùng atime hoặc một lần đọc nền làm đủ bằng chứng; không áp ngưỡng này thành luật ghép nghiệp vụ hay coi cùng ảnh là cùng tin.

Nhánh đã đối chiếu có **10.690 tệp, 1.485.911.454 byte**, không tệp bị loại theo định dạng/giới hạn byte tại lúc khảo sát. Đây là số tệp trong nhánh, chưa là số tin/ảnh HD hoặc lịch sử đầy đủ. Chọn 10 tệp gồm hai mẫu có bằng chứng và tám tệp rải theo mtime để khảo sát; mtime chỉ phục vụ chọn mẫu. Copy thô 1.699.551 byte, giải mã ảnh và kiểm tra size/mtime trước–sau, SHA-256 từng tệp. Dừng sau hai tệp rồi nối đạt đủ 10; tổng khoảng **3,36 giây gồm hai lượt xác minh UI**. Chạy lại: 0 tệp mới, 10 dùng lại. Đây là mẫu nhỏ/cache nóng, chưa benchmark cả nhánh.

Về tốc độ dự kiến: ngoại suy cơ học 3,36 giây/10 tệp ra 10.690 tệp cho khoảng 60 phút, nhưng phép tính lặp cả chi phí xác minh UI và chưa phản ánh phân bố kích thước/chi phí giải mã. Phần truyền thuần 1,49 GB ở 9,1 MB/s từ benchmark cũ chỉ khoảng 2,7 phút, chưa gồm lập manifest, kiểm tra, hash, giải mã, nối phiên hoặc tải ảnh thiếu. Cả hai **không phải thời gian hoàn tất đã đo**. Hướng tối ưu tiếp là chép thô theo lô allowlist rồi tạo thumbnail/đối chiếu riêng, đo trên lô lớn hơn trước khi dự báo cả lịch sử.

`bulk_probe.py` giữ manifest, raw và progress riêng; giới hạn 1–20 tệp, khớp hash thiết bị và đúng nhóm trước khi copy, cần hai bằng chứng ảnh khác nhau khớp UI. Chống trùng byte chỉ tiết kiệm blob; giữ từng đường dẫn nguồn riêng. `sent_at` để trống, `file_modified_epoch` tách riêng, `quality=cache-unverified`, không ghép tin hoặc tạo orders. Lỗi USB/file thay đổi giữ các mục hoàn tất; không ghi đè raw bị thay đổi. Pause/retry thực tế đạt trên mẫu, mất USB giữa tệp mới chỉ kiểm thử tổng hợp, chưa rút cáp vật lý trong lượt này.

Toàn bộ ảnh, manifest, mã nhóm/thiết bị, nhật ký UI và bằng chứng ở `device-local/bulk-white-test`, ngoài Git. Mốc app cũ không bị thay; công cụ nghiên cứu chưa nằm trong UI. Bước tiếp: mở rộng phép đo có kiểm soát trong nhánh này, đối chiếu độ phủ/chất lượng và nguồn ảnh ngoài nhánh; xây chỉ mục tin/ngày riêng rồi tải bù phần thiếu. Không khẳng định copy nhánh là đã lấy đủ lịch sử hơn một năm.

Kiểm chứng cuối: 70 unittest tổng hợp, kiểm tra cú pháp JavaScript và Edge smoke đạt; cả 10 mẫu là JXL đọc được, cả 10 để trống sent_at. So sánh toàn bộ hàng của 5 bảng kho chính với bản sao trước khảo sát không đổi; SQLite quick_check đạt. Gọi lại CLI từ mã repo dùng lại đủ 10 tệp, không pull mới. Chỉ mã và tài liệu sạch được đồng bộ; bundle D8/helper, ảnh, XML, manifest và nhật ký thật không đưa vào Git hoặc CI.

## Lặp thử cục bộ

Đọc manifest và bằng chứng riêng trên máy trước khi dùng; không tạo manifest cho nhánh khác bằng cách đổi mã thư mục. Tạm dừng worker trước khi chạy, không dùng đồng thời hai tiến trình điều khiển ADB. Không đưa các tệp này vào Git. Môi trường build cần JDK có javac và jar; công cụ D8 được tải một lần từ Google, output mặc định ngoài repo.

```powershell
.\.venv\Scripts\python.exe -m pip install -r tools/android/requirements-research.txt
.\.venv\Scripts\python.exe -m tools.android.build_ui_helper
.\.venv\Scripts\python.exe bulk_probe.py --manifest "$env:LOCALAPPDATA\ZaloGalaxy\device-local\bulk-white-test\verified-group-cache-manifest.json" --destination "$env:LOCALAPPDATA\ZaloGalaxy\device-local\bulk-white-test\raw-sample" --limit 10
```

Chạy lại cùng manifest/kho mẫu để nối; manifest đổi thì công cụ từ chối ghi đè lượt cũ. Helper chỉ là công cụ ADB khảo sát, không có dịch vụ mạng hoặc dữ liệu đăng nhập. Muốn chỉ đọc UI, dùng `python -m tools.android.ui_dump --output <đường-dẫn-riêng-ngoài-Git>`; không in XML thật ra terminal.

## Kết quả khảo sát ban đầu (trước xác minh nhánh cache)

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
