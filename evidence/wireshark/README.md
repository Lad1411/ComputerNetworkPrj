# M6 — Capture và giải mã TLS bằng Wireshark (R3, R4; hỗ trợ R6)

Thư mục này chứa minh chứng không có secrets: kết quả `tshark` dạng text.
Ảnh chụp Wireshark cho demo nằm ở mục 4. File `captures/*.pcapng`,
`captures/*_keys.log` và `certs/*.crt` của lần capture này đã được commit (thêm bằng
`git add -f`) để mở lại trong Wireshark; private key `certs/*.key` vẫn chỉ lưu cục bộ.

Các file `tls12_*.txt`, `tls13_*.txt` đã được capture lại ngày **2026-12-10** trên
hệ thống chính thức sau merge PR #2 (`main` tại `b7859a6`; nhánh chạy
`chore/post-merge-evidence` tại `c7759dc`). Dùng `server.py --cert valid --port 8443`
và bộ `certs/` hiện có từ `scripts/generate_certs.sh`, cùng bộ chứng chỉ dùng cho M5;
không sinh lại chứng chỉ trong lần này.

- Môi trường: Windows native, Python 3.12.7 / OpenSSL 3.0.15, Wireshark/tshark 4.6.9.
- Npcap đang chạy; `dumpcap -D` thấy `\Device\NPF_Loopback`
  (`Adapter for loopback traffic capture`). Cả hai capture ghi nhận đúng interface
  này và capture filter `tcp port 8443`.
- TCP `127.0.0.1:8443`, SNI/tên xác minh `localhost`, CA `certs/ca.crt`.

| Capture | Thời điểm gói đầu (UTC+07:00) | Số frame | Cổng client | Exit code script/client |
| --- | --- | --- | --- | --- |
| TLS 1.2 | 2026-12-10 23:54:03.938123900 | 19 | 41732 | 0 / 0 |
| TLS 1.3 | 2026-12-10 23:53:54.174094800 | 21 | 41674 | 0 / 0 |

SHA-256 của các capture cục bộ để đối chiếu đúng phiên:

| File | SHA-256 |
| --- | --- |
| `captures/tls12.pcapng` | `02078b65bd74740bfc6702efcd1f7cf15456c06e595d96f95b905dbd652302d1` |
| `captures/tls13.pcapng` | `57ff0d6329fac4309b230cb4538e3016ae07a97af38ee29f2d5938127f1d44b2` |

Certificate trong cả hai capture đã được đối chiếu với `certs/server.crt`:
SHA-256 trên DER là `2df73e9c8605b7678c7cc8de2f0c0eb10a2ba6da4d18bb059963e095c907ff1b`.
Mỗi capture có đúng một TCP stream và không có block nhúng secrets (DSB).
Chạy lại script sẽ thay capture/key log và các file text tương ứng; nếu sinh lại
chứng chỉ thì phải capture lại trước khi dùng demo.

## 1. Cách tái lập

PowerShell 1, server hợp lệ:

```powershell
python server.py --tls 1.3 --cert valid --port 8443
```

PowerShell 2, capture, chạy client có key log, xuất minh chứng:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\capture_tls.ps1 -Tls 1.3 -Python python
```

Dừng server, khởi động lại với `--tls 1.2`, rồi chạy script với `-Tls 1.2`.
Các lệnh trên dùng Python đã có trong PATH của máy capture.

`scripts/capture_tls.ps1` thực hiện các bước sau:

1. Kiểm tra port server đã mở.
2. Chạy `dumpcap` trên `\Device\NPF_Loopback` với capture filter `tcp port <Port>` trước khi client mở TCP.
3. Đặt `SSLKEYLOGFILE=captures\tls<v>_keys.log`, chạy `client.py`, rồi xóa biến môi trường.
4. Dừng capture và lưu `captures\tls<v>.pcapng`.
5. Ghi `tls<v>_no_keylog.txt` (tshark không nạp key log) và `tls<v>_with_keylog.txt` (có key log, có Follow TLS Stream).

Script trả exit code 0 khi client thành công và stream giải mã chứa đúng message.

Kết quả capture chính thức:

| | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Version trong ServerHello | `tls.handshake.version = 0x0303` | `supported_versions = 0x0304` (legacy_version vẫn là 0x0303) |
| Cipher suite | `0xc030` = ECDHE-RSA-AES256-GCM-SHA384 | `0x1302` = TLS_AES_256_GCM_SHA384 |
| Plaintext `Hello TLS` khi chưa có key log | 0 frame | 0 frame |
| Plaintext sau khi nạp key log (Follow TLS Stream) | 2 lần (gửi + echo) | 2 lần (gửi + echo) |

Phiên bản TLS 1.3 phải xác nhận qua extension `supported_versions` trong
ServerHello, vì trường `legacy_version` luôn là `0x0303` (RFC 8446 §4.1.3, §4.2.1).

## 2. Các flight quan sát được

Bỏ qua TCP 3-way handshake (frame 1–3) và các ACK thuần TCP. Một flight là nhóm
message liên tiếp do một bên gửi trước khi phải chờ bên kia.

### TLS 1.2 — full handshake ECDHE (`tls12_with_keylog.txt`)

| Flight | Frame | Hướng | Message |
| --- | --- | --- | --- |
| 1 | 4 | C → S | ClientHello (SNI=localhost) |
| 2 | 6 | S → C | ServerHello, Certificate, ServerKeyExchange, ServerHelloDone |
| 3 | 8 | C → S | ClientKeyExchange, ChangeCipherSpec, Finished |
| 4 | 10 | S → C | NewSessionTicket, ChangeCipherSpec, Finished |
| data | 12 / 14 | C → S / S → C | Application Data (`Hello TLS` / echo) |

Client chỉ gửi Application Data sau khi nhận Finished của server ở flight 4.
Vậy cần 2 lượt khứ hồi: (1→2) và (3→4), tức **2 RTT** trước dữ liệu ứng dụng
(RFC 5246 §7.3). ChangeCipherSpec ở TLS 1.2 là bước đổi khóa thật: các record
sau nó được mã hóa bằng khóa vừa thỏa thuận.

### TLS 1.3 — full handshake ECDHE (`tls13_with_keylog.txt`)

| Flight | Frame | Hướng | Message |
| --- | --- | --- | --- |
| 1 | 4 | C → S | ClientHello (key_share, supported_versions, SNI=localhost) |
| 2 | 6 | S → C | ServerHello, ChangeCipherSpec*, {EncryptedExtensions, Certificate, CertificateVerify, Finished} |
| 3 | 8 | C → S | ChangeCipherSpec*, {Finished} |
| sau handshake | 11, 14 | S → C | {NewSessionTicket} ×2 |
| data | 10 / 16 | C → S / S → C | Application Data (`Hello TLS` / echo) |

`{...}` là message được mã hóa: handshake traffic key cho flight 2–3, application traffic key cho NewSessionTicket (RFC 8446 §4.6). Client có thể gửi
Application Data ngay sau Finished của mình ở flight 3, nên chỉ cần **1 RTT**
(1→2). NewSessionTicket là message sau handshake và không chặn dữ liệu của
client; ở lần capture này client đã gửi data tại frame 10, trước cả hai ticket
(frame 11, 14). Client không dùng ticket này (không có resumption hay 0-RTT).

\* ChangeCipherSpec trong TLS 1.3 là "middlebox compatibility mode" (RFC 8446
§D.4). Đây là record giả một byte để middlebox cũ không chặn kết nối. Nó không
đổi khóa: TLS 1.3 chuyển sang khóa mã hóa ngay sau ServerHello theo key schedule.

### Bàn giao cho Đức (M3)

| Tiêu chí | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Flight TLS trước client Application Data | 4 (C, S, C, S) | 3 (C, S, C); client gửi data sau flight 3 |
| RTT TLS trước client Application Data (không tính TCP) | 2 | 1 |
| Session resumption / HelloRetryRequest trong capture | Không | Không |

TLS 1.2 có Certificate và ServerKeyExchange trong full handshake. TLS 1.3 có
Certificate/CertificateVerify, key_share X25519 trong ServerHello, không chọn
PSK; mỗi capture chỉ có một ClientHello và một ServerHello, không có
HelloRetryRequest hay extension early_data.

Thời gian tương đối từ ClientHello đến Finished cuối trong capture loopback:
TLS 1.2 từ frame 4 đến 10 là **6,7612 ms**; TLS 1.3 từ frame 4 đến 8 là
**15,8641 ms**. Đây là một phiên mỗi phiên bản có bật capture/key log, gồm xử lý
mật mã và lập lịch; không phải phép đo RTT mạng hay số đo `do_handshake()` của
benchmark. Số liệu so sánh hiệu năng chính thức vẫn lấy từ `benchmark.py` (M3),
không chạy lại benchmark trong lần capture này.

Cả hai capture có client FIN, server Close Notify rồi client RST ở cuối;
server ghi `shutdown error: [WinError 10053]` sau echo thành công. Kết quả đạt
áp dụng cho handshake/xác minh chứng chỉ/echo/giải mã, không khẳng định đóng TLS
sạch. Probe kiểm tra port trước capture gây một lỗi handshake EOF riêng trên
server. Capture không có interface statistics block nên số gói drop không xác định.

## 3. So sánh trước và sau khi nạp key log

- **Không có key log** (`tls13_no_keylog.txt`): sau ServerHello mọi record hiện là
  `Application Data`. Certificate, CertificateVerify và Finished của TLS 1.3 không
  đọc được. Chỉ phân tích được ClientHello (type 1) và ServerHello (type 2).
  Không frame nào chứa `Hello TLS`. Với TLS 1.2 vẫn đọc được Certificate và
  ServerKeyExchange vì chúng gửi trước ChangeCipherSpec, nhưng Finished và
  Application Data đã mã hóa.
- **Có key log** (`*_with_keylog.txt`): Wireshark dẫn xuất khóa từ secrets mà client
  ghi qua `SSLKEYLOGFILE` (TLS 1.3: `CLIENT/SERVER_HANDSHAKE_TRAFFIC_SECRET`,
  `CLIENT/SERVER_TRAFFIC_SECRET_0`; TLS 1.2: `CLIENT_RANDOM` + master secret). Nhờ
  đó nó giải mã được handshake TLS 1.3 và Follow TLS Stream hiển thị `Hello TLS`
  hai chiều. Ai có key log thì giải mã được phiên đó, nên key log phải giữ cục bộ.

## 4. Ảnh chụp Wireshark cần làm thủ công cho demo

**Trạng thái:** đã chụp đủ 7 ảnh PNG bên dưới ngày 17/12/2026 và lưu trong thư mục
này (ảnh "before" chụp với Preferences TLS trống key log, đã cắt thanh taskbar
Windows). Ảnh chụp trên lần capture 8443 của Vĩnh ngày 17/12/2026; các frame
flight/data khớp bảng §2 (ticket đầu có thể lệch 1 frame do đua Ack/ticket).

Làm trên capture chính thức (cổng 8443), lưu ảnh PNG vào thư mục này:

1. Mở Wireshark, chọn Edit → Preferences → Protocols → TLS, **xóa** đường dẫn
   `(Pre)-Master-Secret log filename`, rồi OK.
2. File → Open `captures/tls13.pcapng`, đặt display filter `tcp.port == 8443`.
   Nếu cột Protocol không hiện TLS thì dùng Analyze → Decode As… → TCP port 8443 → TLS.
3. Chụp `tls13_flights.png`: danh sách gói thấy ClientHello, ServerHello và các record mã hóa.
4. Chụp `tls13_before_keylog.png`: chọn frame Application Data, panel chi tiết chỉ có
   "Encrypted Application Data".
5. Preferences → Protocols → TLS → `(Pre)-Master-Secret log filename` = `captures\tls13_keys.log`,
   OK (Wireshark tự dissect lại; nếu không thì dùng View → Reload).
6. Chuột phải frame Application Data → Follow → TLS Stream. Chụp `tls13_after_keylog.png`
   thấy `Hello TLS` hai chiều.
7. Mở rộng ServerHello → Extension: supported_versions, chụp `tls13_supported_versions.png`.
8. Lặp lại các bước 1–6 với `tls12.pcapng` / `tls12_keys.log`: `tls12_flights.png`,
   `tls12_before_keylog.png`, `tls12_after_keylog.png`.

Trước ảnh "before" luôn xóa đường dẫn key log cũ và mở lại capture. Không dùng
capture đã nhúng secrets (DSB) và không đưa key log lên Git.
