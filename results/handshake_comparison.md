# M3 — So sánh handshake TLS 1.2 và TLS 1.3

## Điều kiện và cách đo

- Ngày đo: 2026-12-10T09:26:34+07:00 (TLS 1.2), 2026-12-10T09:26:35+07:00 (TLS 1.3), múi giờ UTC+07:00.
- Hệ điều hành: Windows-11-10.0.26300-SP0; Windows native, không WSL/Docker.
- CPU: 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz.
- Python 3.12.7; thư viện `ssl` dùng **OpenSSL 3.0.15 3 Sep 2024**.
- OpenSSL CLI tạo/kiểm tra chứng chỉ: **OpenSSL 3.5.4 30 Sep 2025 (Library: OpenSSL 3.5.4 30 Sep 2025)**. Bản CLI và bản liên kết với Python khác nhau.
- Server và benchmark trên cùng máy, TCP loopback `127.0.0.1:8443`, SNI/tên xác minh `localhost`, CA `certs/ca.crt`, chứng chỉ `certs/server.crt`, khóa RSA 2048 bit `certs/server.key`.
- Mỗi phiên bản: 3 lần warm-up không ghi CSV, sau đó 30 lần đo thành công tuần tự. Server được dừng trước khi đổi phiên bản; dùng cùng bộ chứng chỉ.
- Mỗi lần tạo context mới xác minh CA/hostname và TCP connection mới; ghim `minimum_version = maximum_version`. TLS 1.2 giới hạn `ECDHE+AESGCM`; TLS 1.3 dùng cấu hình mặc định của Python/OpenSSL.
- `wrap_socket(do_handshake_on_connect=False)` thực hiện trước đo; `time.perf_counter()` đặt ngay trước/sau `do_handshake()`. Không tính tạo context, TCP connect, echo hay đóng socket.
- Xóa `SSLKEYLOGFILE` trước mọi context của benchmark. Không khởi chạy capture khi đo; không thấy tiến trình dumpcap/tshark/Wireshark trong lần kiểm tra trước đo. Kiểm tra riêng với biến keylog được đặt xác nhận benchmark không tạo file secrets.
- Cả 60 mẫu có `session_reused=False`, đúng phiên bản yêu cầu. Không truyền session cũ hay gửi early data. Không ghi mẫu lỗi và không tự retry.
- Chứng chỉ được sinh bằng `bash scripts/generate_certs.sh` (đã xác minh các lần chạy fresh, refuse và `--force`).

## Kết quả thực đo

CSV gốc: [TLS 1.2](handshake_tls12.csv), [TLS 1.3](handshake_tls13.csv).
Bảng và thống kê dưới đây được tính bằng script Python từ CSV, dùng `statistics.stdev` (độ lệch chuẩn mẫu), làm tròn 6 chữ số thập phân; không điền tay số đo.

| Tiêu chí | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Full handshake thông thường trước client application data (không TCP) | 2 RTT | 1 RTT |
| Flight quan sát được trong capture fixture M6 | 4 (C → S → C → S) | 3 (C → S → C) |
| Số mẫu thành công | 30 | 30 |
| Mean handshake (ms) | 2.747313 | 2.233373 |
| Median handshake (ms) | 2.464000 | 2.083500 |
| Stdev handshake (ms) | 1.495018 | 0.399309 |
| Min handshake (ms) | 1.832600 | 1.825900 |
| Max handshake (ms) | 10.276200 | 3.256900 |
| Cipher thực tế (mọi mẫu) | `ECDHE-RSA-AES256-GCM-SHA384` | `TLS_AES_256_GCM_SHA384` |
| Session reused (mọi mẫu) | False | False |

Trong lần đo này, mean TLS 1.3 thấp hơn TLS 1.2. Đây là kết quả của một lần chạy trên máy và điều kiện nêu trên; không suy ra TLS 1.3 luôn nhanh gấp đôi hoặc luôn chậm hơn. Mẫu TLS 1.2 có một giá trị ngoại lai (max 10.276200 ms) kéo mean và stdev lên, nên median đại diện hơn mean. Chênh lệch giữa hai phiên bản chỉ vài phần mười ms, cùng cỡ với độ lệch chuẩn; giả thuyết (chưa kiểm chứng) là nhiễu lập lịch của hệ điều hành trên loopback có thể chi phối chênh lệch này, nên cần đo lặp lại nhiều lần trước khi kết luận phiên bản nào nhanh hơn.

## Flight và số RTT

Nguồn: [bàn giao M6 trong evidence/wireshark/README.md](../evidence/wireshark/README.md#2-các-flight-quan-sát-được).
Capture đó dùng **fixture phát triển `.dev-certs/`, server thay thế, cổng 8643**; phải **capture lại với `server.py` và chứng chỉ M1 sau merge**, cổng 8443. Số flight dưới đây chưa được xác minh bằng capture của server mới.

TLS 1.2 ECDHE full handshake quan sát được:

1. C → S: ClientHello (frame 4).
2. S → C: ServerHello, Certificate, ServerKeyExchange, ServerHelloDone (frame 6).
3. C → S: ClientKeyExchange, ChangeCipherSpec, Finished (frame 8).
4. S → C: NewSessionTicket, ChangeCipherSpec, Finished (frame 10).

Client gửi Application Data sau Finished của server: hai vòng khứ hồi (1 → 2 và 3 → 4), tức **2 RTT**.

TLS 1.3 ECDHE full handshake quan sát được:

1. C → S: ClientHello có key_share, supported_versions (frame 4).
2. S → C: ServerHello, ChangeCipherSpec tương thích; EncryptedExtensions, Certificate, CertificateVerify, Finished được mã hóa (frame 6).
3. C → S: ChangeCipherSpec tương thích và Finished được mã hóa (frame 8).

Client có thể gửi Application Data ngay sau Finished của mình ở flight 3: chỉ cần **1 RTT** (1 → 2). Hai NewSessionTicket sau đó không chặn dữ liệu ứng dụng. ChangeCipherSpec TLS 1.3 phục vụ tương thích middlebox, không phải bước đổi khóa như TLS 1.2.

M6 ghi nhận không có session resumption/HelloRetryRequest trong capture fixture. Benchmark hiện tại kiểm tra không reuse session, nhưng chưa có capture mới để xác nhận trực tiếp số flight hoặc loại trừ HelloRetryRequest trên `server.py`. Đếm nhóm message theo hướng/chờ phản hồi, không đếm packet; bỏ qua TCP 3-way handshake và ACK thuần TCP.

## RTT và thời gian handshake khác nhau

Số RTT mô tả số vòng trao đổi giao thức trước khi client có thể gửi dữ liệu. RTT mạng là độ trễ một lượt đi-về; `handshake_ms` là thời gian thực từ lời gọi `do_handshake()` ở client, gồm chờ mạng, xử lý mật mã, xác minh chứng chỉ và lập lịch hai tiến trình. Không lấy số flight, số packet hoặc thời gian này làm phép đo trực tiếp RTT mạng.

Loopback có độ trễ mạng rất nhỏ nên chi phí CPU, hệ điều hành, tải nền và nhiễu lập lịch có thể chi phối. Chỉ đo 30 mẫu trong một lần chạy mỗi phiên bản, không đo RTT mạng riêng, không mô phỏng WAN/LAN hoặc kiểm soát tải nền/chế độ nguồn. Vì vậy giảm từ 2 RTT xuống 1 RTT không đảm bảo giảm một nửa thời gian handshake đo được trên localhost.
