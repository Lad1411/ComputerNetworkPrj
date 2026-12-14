# Nghiệm thu thực hành TLS — 11/12/2026

## Kết luận

**25/25 test đạt**, không failure, error hay skip. Code M1–M6 đã có; lần xác minh này kiểm thử M1–M3, chạy client thật trong M5, chạy thử lệnh demo trên port 8443 và giải mã lại hai capture M6 hiện có. Không phát sinh thay đổi vào `server.py`, `client.py`, `benchmark.py` hay test hiện có.

Kết quả xác nhận trong phạm vi lab R1–R6, không phải đánh giá production. Chưa ghi nhận diễn tập có bấm giờ, chạy trên máy bảo vệ khác hay hoàn tất bảy ảnh Wireshark thủ công của Vĩnh.

## Môi trường và nguồn code

- Thời gian bộ test: **11/12/2026 16:16:40–16:17:05, UTC+07:00**.
- Windows 11 `10.0.26300`, Python **3.12.7**.
- OpenSSL liên kết Python: **3.0.15**; OpenSSL CLI native: **3.5.4** tại `C:\Program Files\Git\mingw64\bin\openssl.exe`.
- Wireshark/tshark **4.6.9**; interface loopback đã thấy trong danh sách dumpcap.
- Nhánh kiểm thử: `chore/post-merge-evidence`, HEAD **`59276068f9c951effb8870cc6ea41d2f529eac16`**. Đây là commit chứa code/minh chứng của PR #3 đã merge; README và slide được bổ sung sau lượt test, còn kết quả kiểm thử gắn với code tại commit nêu trên.
- `TLS_SERVER_TEST_PORT=8743`, `TLS_TEST_PORT=8543`; M3 thử kết nối bị từ chối ở 8744. Key logging đã tắt khi chạy test và demo echo.

## Kết quả suite

| Suite | Test chạy | Failure | Error | Skip | Thời gian | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| `tests.test_server` — M1/M2/M3 | 21 | 0 | 0 | 0 | 21.495 s | Đạt |
| `tests.test_certificates` — M5 dùng client thật | 4 | 0 | 0 | 0 | 3.164 s | Đạt |
| **Tổng** | **25** | **0** | **0** | **0** | **24.659 s** | **Đạt** |

Log mới: [M1–M3](../evidence/acceptance/2026-12-11/test_server.log), [M5](../evidence/acceptance/2026-12-11/test_certificates.log), [thông tin môi trường và checksum](../evidence/acceptance/2026-12-11/summary.json). Log bốn trường hợp certificate được lưu riêng tại `evidence/acceptance/2026-12-11/certificates/`, không thay bộ minh chứng chính thức ngày 10/12.

Phạm vi các test đã chạy:

- **M1 — 6 test:** chain/hostname, expired đúng hạn, mismatch đúng tên, extension, CA còn hạn qua ngày bảo vệ, cert/key khớp.
- **M2 — 9 test:** echo TLS 1.2/1.3, ECDHE + AEAD, dữ liệu UTF-8 chia nhiều record, pin version, server tiếp tục sau client lỗi, deadline client chậm, từ chối dòng quá lớn, nạp cert lỗi và log version/cipher.
- **M3 — 6 test:** schema/số dòng CSV theo phiên bản, không thay output phiên bản khác, lỗi certificate/version/server-down không thành mẫu đo, không ghi key log thừa kế.
- **M5 — 4 test:** valid OK; expired exit 4/code 10; mismatch exit 4/code 62; baseline valid sau hai trường hợp lỗi.

## Chạy thử kịch bản demo trên cổng chính thức

Các lệnh OpenSSL xem subject/issuer/dates/SAN và verify `localhost` đã chạy thành công trên bộ chứng chỉ hiện có. Bốn cấu hình dưới đây chạy tuần tự trên **127.0.0.1:8443**, cùng CA và hostname:

| TLS | Cert | Client exit | Kết quả |
| --- | --- | ---: | --- |
| 1.2 | valid | 0 | `RESULT=OK`, echo đúng |
| 1.3 | valid | 0 | `RESULT=OK`, echo đúng |
| 1.3 | expired | 4 | `verify_code=10` |
| 1.3 | mismatch | 4 | `verify_code=62` |

[Log demo](../evidence/acceptance/2026-12-11/demo_preflight.log) chứa public certificate metadata và stdout/stderr client. Chạy thử tự động này xác nhận lệnh/kết quả; chưa thay cho diễn tập thuyết trình 2 phút 30 giây của người trình bày.

## Đối chiếu lại M6 và dữ liệu M3

Đọc lại capture có sẵn bằng tshark, không capture lại hoặc thay file:

| | TLS 1.2 | TLS 1.3 |
| --- | ---: | ---: |
| Frame | 19 | 21 |
| Frame thấy `Hello TLS` khi không có key log | 0 | 0 |
| Số lần `Hello TLS` trong Follow TLS Stream có key log | 2 | 2 |

Hai capture có SHA-256 khớp [bàn giao M6](../evidence/wireshark/README.md). Hai CSV gốc vẫn có **30 mẫu mỗi phiên bản**; số liệu benchmark và bảng flight giữ nguyên từ báo cáo ngày 10/12/2026. Không có một lượt đo 60 mẫu mới trong lần nghiệm thu này; test M3 tạo CSV thử riêng trong thư mục tạm.

[Kết quả kiểm tra demo/capture dạng JSON](../evidence/acceptance/2026-12-11/demo_preflight.json).

## Lỗi môi trường cũ và cách xác minh lại

Log thử ngày 10/12 ghi 18 test, 13 error do `PermissionError` khi mở `server.log` trong thư mục do `tempfile.mkdtemp()` tạo. Lượt này đã tái hiện được lỗi tương tự trong sandbox, kể cả khi thư mục tạm nằm trong workspace. Đây là lỗi môi trường quyền ghi; chưa phải kết quả chức năng TLS.

Lượt đạt dùng cùng code/test, đặt temp bên trong `.validation/temp`, chọn OpenSSL native của Git và chạy với quyền cho phép tạo/ghi file tạm. Không sửa test để bỏ assertion, không bỏ qua trường hợp lỗi và không đổi cơ chế xác minh certificate. Đường dẫn `Git/usr/bin/openssl.exe` phụ thuộc MSYS và từng lỗi `CreateFileMapping` trong sandbox; dùng bản native `Git/mingw64/bin/openssl.exe` tránh phụ thuộc này.

Toàn bộ **13 file** trong bộ cert/capture/CSV được kiểm tra checksum trước/sau bộ test và giữ nguyên, gồm cả khóa và key log cục bộ. JSON bàn giao chỉ ghi hash của artifact không phải secret. Hướng dẫn tự chạy suite nằm ở [README §5](../README.md#5-chạy-bộ-test-tự-động).

## Phần chuẩn bị bảo vệ đã bổ sung

- [README gốc](../README.md): setup, CLI, test, benchmark, Wireshark và tài liệu liên quan.
- Ba slide phần Đức tại thời điểm 11/12/2026 (PPTX và PDF dự phòng): TLS, ECDHE/xác thực, 2 RTT/1 RTT và median đo thật.
- [Hướng dẫn bảo vệ](../docs/Defense_Guide.md): lời thoại, demo, 18 câu hỏi và phương án dự phòng.

PPTX đã được mở và xuất bằng **Microsoft PowerPoint 16.0** thành PDF 3 trang và ba ảnh PNG 1920×1080. Đã xem cả ba ảnh, kiểm tra chữ tiếng Việt, sơ đồ và số liệu; đo text frame không còn tràn chiều cao. Mỗi slide có speaker notes; median trên slide được tính trực tiếp từ CSV. Các liên kết file trong README/hướng dẫn/báo cáo đã kiểm tra tồn tại. [Kết quả kiểm tra tài liệu](../evidence/acceptance/2026-12-11/delivery_checks.json).

README, slide và báo cáo này tạo thành bộ tài liệu bàn giao phần Đức. Việc diễn tập thực tế và ghép phần Vĩnh được để thành checklist trong hướng dẫn.

Cập nhật 14/12/2026: PPTX đã được thay bằng [deck LaTeX Beamer HUST cả nhóm](../docs/slides/TLS_Defense.pdf) (một bìa + 5 slide lý thuyết, Đức 1–3, Vĩnh 4–5); [nguồn và lệnh build](../docs/slides/beamer/README.md). Mô tả xuất PowerPoint ở trên giữ nguyên như lịch sử kiểm tra ngày 11/12/2026.
