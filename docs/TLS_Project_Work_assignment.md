# Project 26 — Transport Layer Security (TLS)

## Phân công thực hành và kế hoạch bảo vệ

| Thành viên | MSSV | Phạm vi chính | Nhánh Git |
| --- | --- | --- | --- |
| **Lê Anh Đức** | 202417112 | M1: Private CA và certificate; M2: TLS Echo Server; M3: benchmark handshake | `feature/server` |
| **Lê Đình Vĩnh** | 202417221 | M4: TLS Echo Client; M5: kiểm thử certificate; M6: Wireshark | `feature/client` |

**Môi trường thống nhất:** Windows native (Windows 10/11, Python 3.12.x, OpenSSL 3.x, Wireshark 4.x, Git Bash và PowerShell). Không cần WSL, máy ảo hoặc Docker.

**Bảo vệ:** 5 phút lý thuyết + 5 phút demo + 5 phút hỏi đáp. Lịch của nhóm theo đề đã cung cấp: 23/12/2026, offline.

Tài liệu này là kế hoạch thực hiện; checkbox chưa phản ánh toàn bộ kết quả triển khai. Trạng thái được đối chiếu ngày 11/12/2026 tại [README](../README.md) và [báo cáo nghiệm thu](../results/acceptance_tests.md). Hai thành viên học toàn bộ 5 chương của [TLS_Learning_Hub.html](../theory/TLS_Learning_Hub.html); không chia lý thuyết thành hai phần chỉ một người biết.

## 1. Phạm vi và phân chia công việc

| Mã yêu cầu | Yêu cầu thực hành trong đề | Module / phụ trách |
| --- | --- | --- |
| R1 | Create a private CA and a server certificate with OpenSSL | M1 — Đức |
| R2 | Write a TLS echo server/client (Python ssl) | M2 — Đức; M4 — Vĩnh |
| R3 | Capture the handshake | M6 — Vĩnh |
| R4 | Decrypt traffic in Wireshark using SSLKEYLOGFILE | M6 — Vĩnh |
| R5 | Test expired/mismatched certificates | M5 — Vĩnh (M1 cung cấp chứng chỉ lỗi) |
| R6 | Compare handshake RTTs of TLS 1.2 and 1.3 | M3 — Đức (M6 bàn giao capture) |

### Khối lượng dự kiến

| Người | Module | Ước tính |
| --- | --- | ---: |
| Đức | M1. Private CA và bộ chứng chỉ | 3 giờ |
| Đức | M2. TLS Echo Server | 3 giờ |
| Đức | M3. Benchmark và so sánh RTT | 3 giờ |
| Vĩnh | M4. TLS Echo Client | 3 giờ |
| Vĩnh | M5. Kiểm thử certificate | 2 giờ |
| Vĩnh | M6. Capture và giải mã Wireshark | 4 giờ |
| | **Tổng Đức / Vĩnh** | **9 giờ / 9 giờ** |

Đây là ước tính thực hành để cân bằng việc, không phải thời gian thực đo; không tính học lý thuyết, chuẩn bị slide và diễn tập. Hai người cùng chịu trách nhiệm tích hợp và nghiệm thu; khi phát sinh vướng mắc, hỗ trợ nhau thay vì giữ cứng số giờ.

## 2. Cấu hình môi trường chạy (cả hai thực hiện trước khi code)

### 2.1. Cài đặt công cụ trên Windows

| Công cụ | Phiên bản / lựa chọn | Cài đặt |
| --- | --- | --- |
| Windows | 10 hoặc 11, ưu tiên máy Windows 11 đang được hỗ trợ | Không cần WSL |
| Python | 3.12.x, cùng phiên bản trên hai máy nếu có thể | [Python for Windows](https://www.python.org/downloads/windows/): chọn runtime/installer 3.12.x phù hợp kiến trúc máy. Nếu dùng installer truyền thống, bật Add python.exe to PATH; nếu dùng Python install manager, cài runtime 3.12. |
| Git và Git Bash | Git for Windows | [Tải Git](https://git-scm.com/downloads/win), cài mặc định để có Git Bash và Git trong terminal. |
| OpenSSL CLI | 3.x | Ưu tiên bản OpenSSL đi kèm Git for Windows; mở **Git Bash** để chạy `openssl version`. Nếu thiếu, cài/cập nhật Git for Windows từ trang chính thức hoặc cài một bản OpenSSL 3.x dành cho Windows đáng tin cậy và thêm thư mục chứa `openssl.exe` vào PATH; kiểm tra lại trong Git Bash. |
| Wireshark | 4.x | [Tải Wireshark](https://www.wireshark.org/download.html), giữ tùy chọn cài Npcap trong installer. |
| Npcap | Bản được Wireshark hỗ trợ | Cho phép bắt gói loopback; nếu installer chưa có thì tải từ [Npcap](https://npcap.com/#download). Không cần WinPcap hoặc adapter mạng ảo riêng. |
| Editor | VS Code hoặc editor đang dùng | Tùy chọn; không cần IDE chuyên biệt. |

Mở terminal mới sau khi cài. Python chỉ dùng thư viện chuẩn `ssl`, `socket`, `argparse`, `time`, `csv`, `statistics`, `pathlib`, `unittest` (nếu dùng). Không cần `pip install` bất kỳ package bên ngoài nào; không cần requirements.txt.

### 2.2. Kiểm tra công cụ

**PowerShell:**

```powershell
py -3.12 --version
# Neu khong co lenh py, dung python --version va xac nhan 3.12.x
git --version
py -3.12 -c "import ssl; print(ssl.OPENSSL_VERSION); print(ssl.HAS_TLSv1_3)"
```

Nếu máy không có `py` nhưng `python` đúng 3.12.x thì thay `py -3.12` bằng `python` trong các lệnh khởi tạo. Nếu cả hai không chạy được, kiểm tra cài Python/PATH. Dòng `HAS_TLSv1_3` phải là `True`. OpenSSL Python sử dụng không nhất thiết cùng bản với OpenSSL CLI.

**Git Bash:**

```bash
git --version
command -v openssl
openssl version
```

Phải có OpenSSL 3.x. Nếu PowerShell không nhận `openssl` nhưng Git Bash nhận đúng bản, vẫn đạt: toàn bộ thao tác OpenSSL chạy trong Git Bash, không bắt buộc sửa PATH toàn hệ thống.

**Wireshark:** mở chương trình, vào Help → About Wireshark để kiểm tra version. Trên màn hình Capture, phải thấy `Adapter for loopback traffic capture` (tên có thể khác nhẹ tùy phiên bản). Nếu không thấy, kiểm tra/cài lại Npcap và quyền capture; chọn đúng adapter, không chọn Wi-Fi/Ethernet để bắt gói localhost.

### 2.3. Khởi tạo project

Một người tạo repository Git, commit cấu trúc và hợp đồng giao tiếp ở mục 3 vào `main`, chia sẻ URL repo. Cả hai clone repo về máy Windows.

```powershell
# Thay URL bang URL repository thuc te cua nhom
git clone "REPLACE_WITH_REPOSITORY_URL" TLS-Project
cd TLS-Project
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -c "import ssl; print(ssl.OPENSSL_VERSION); print(ssl.HAS_TLSv1_3)"
New-Item -ItemType Directory -Force -Path certs,captures,results,evidence | Out-Null
```

Để không phải thay đổi PowerShell Execution Policy, tài liệu dùng trực tiếp đường dẫn tương đối **`.\.venv\Scripts\python.exe`** như các lệnh trên và dưới. Không bắt buộc activate venv. Nếu muốn activate, chạy `.\.venv\Scripts\Activate.ps1` khi chính sách máy cho phép; sau đó `python` sẽ là Python trong venv.

Mở Git Bash tại thư mục gốc của project (Open Git Bash here); kiểm tra `pwd`. Chạy script tạo chứng chỉ ở mục 6 sau khi module M1 đã có. Lưu tất cả script `.sh` với line ending LF (không CRLF). Không bật WSL.

## 3. Kiến trúc, giao diện và cấu trúc thư mục

### 3.1. Mô hình

```text
                 Private CA (OpenSSL, M1)
                   /                 \
              signs cert          ca.crt (trust anchor)
                 /                     \
        TLS Echo Server <----------> TLS Echo Client
            M2: Đức                  M4: Vĩnh
                 TCP 127.0.0.1:8443 + TLS 1.2/1.3
                /                       \
        M3: benchmark          M5: certificate tests
                \                       /
                 M6: Wireshark capture & decrypt
```

Server gửi lại nguyên văn thông điệp UTF-8 do client gửi; client xác minh chứng chỉ server bằng Private CA. Không có xác thực client bằng certificate (mTLS). Tất cả demo chạy trên một máy Windows bằng loopback, không phụ thuộc Internet/Wi-Fi.

### 3.2. Hợp đồng giao tiếp — thống nhất trước khi chia nhánh

| Tham số | Giá trị / quy ước |
| --- | --- |
| TCP host mặc định | `127.0.0.1` |
| Port mặc định | `8443` |
| Tên xác minh (SNI và hostname) | `localhost`, không thay bằng IP khi kiểm tra SAN DNS |
| CA phía client | `certs/ca.crt` |
| SAN hợp lệ | `DNS:localhost` |
| SAN chứng chỉ sai tên | `DNS:wrong.local`, không có `localhost` |
| Chế độ certificate server | `valid`, `expired`, `mismatch` |
| TLS version | `--tls 1.2` hoặc `--tls 1.3`; cố định cả minimum_version và maximum_version đúng phiên bản yêu cầu |
| Echo protocol | UTF-8, một dòng kết thúc bằng `\n`. Client tự thêm newline nếu chưa có; server đọc đủ dòng rồi trả lại nguyên byte. |
| Server CLI | `--host`, `--port`, `--tls`, `--cert` |
| Client CLI | `--host`, `--port`, `--hostname`, `--ca`, `--tls`, `--message` |
| Benchmark CLI | `--host`, `--port`, `--hostname`, `--ca`, `--tls`, `--runs`, `--output` |
| Client kết quả | Exit code 0 khi handshake/echo thành công; khác 0 nếu TCP/TLS/echo lỗi. Hiển thị thông báo xác minh cụ thể nếu có. |
| Benchmark connection | Kết nối mới mỗi lần, không gửi lại session cũ; nếu không gửi echo thì server xử lý EOF bình thường. |

Client sử dụng `ssl.create_default_context(cafile=...)` với `CERT_REQUIRED` và kiểm tra hostname; `server_hostname=localhost` mặc định. Không bật chế độ bỏ qua xác minh. TLS 1.2 dùng cipher suite ECDHE + AEAD (thống nhất RSA server key 2048 bit, ví dụ `ECDHE-RSA-AES128-GCM-SHA256`); TLS 1.3 dùng full handshake ECDHE, thuật toán mặc định an toàn của Python/OpenSSL và ghi lại suite thực tế. Cả hai ghi nhận phiên bản TLS được thương lượng.

### 3.3. Cấu trúc project và quyền sở hữu file

```text
TLS-Project/
├── README.md                       # Cả hai: setup, lệnh chạy, demo
├── .gitignore                      # Cả hai: khóa và dữ liệu cục bộ
├── .gitattributes                  # Cả hai: *.sh text eol=lf
├── server.py                       # Đức — M2
├── benchmark.py                    # Đức — M3
├── client.py                       # Vĩnh — M4
├── scripts/
│   ├── generate_certs.sh           # Đức — M1
│   └── openssl.cnf                 # Đức — M1, cấu hình CA/extension
├── certs/                          # Sinh cục bộ từ M1, không commit secrets
│   ├── ca.crt
│   ├── ca.key
│   ├── server.key
│   ├── server.csr
│   ├── server.crt
│   ├── expired.crt
│   └── mismatched.crt
├── tests/
│   └── test_certificates.py        # Vĩnh — M5 (script test hoặc unittest)
├── captures/                       # Vĩnh — M6
│   ├── tls12.pcapng
│   ├── tls13.pcapng
│   ├── tls12_keys.log              # Chỉ lưu cục bộ
│   └── tls13_keys.log              # Chỉ lưu cục bộ
├── results/
│   ├── certificate_tests.md        # Vĩnh — M5
│   ├── handshake_tls12.csv          # Đức — M3
│   ├── handshake_tls13.csv          # Đức — M3
│   └── handshake_comparison.md      # Đức — M3 (Vĩnh cung cấp flight từ capture)
└── evidence/
    ├── certificates/              # Vĩnh — M5
    └── wireshark/                 # Vĩnh — M6
```

Một bộ `server.key` dùng chung cho ba server certificate trong lab để cô lập lỗi. Nếu đổi sang key riêng thì M1/M2 phải thống nhất ánh xạ cert/key trước. CA database, serial, thư mục newcerts và fixture phát triển để trong các thư mục cục bộ; không phụ thuộc file do một người tạo trên máy cá nhân. Chia sẻ `ca.crt` là được phép; không cần chia sẻ `ca.key`.

Tối thiểu `.gitignore` cần loại trừ:

```gitignore
.venv/
__pycache__/
*.pyc
*.key
*.pem
*.p12
*.pfx
certs/
.dev-certs/
ca-work/
captures/*keys*.log
captures/*.pcapng
captures/*.pcap
```

M1 commit script/cấu hình thay vì commit bộ khóa. Giữ capture và key log demo trên máy bảo vệ, chỉ chia sẻ trực tiếp khi cần trong nhóm; không đưa capture có nhúng secrets lên Git. Có thể lưu ảnh và bảng kết quả đã kiểm tra không chứa khóa vào repo. Dữ liệu chỉ là chuỗi test giả lập, không bắt/giải mã lưu lượng của người khác.

## 4. Đức — 3 module (9 giờ dự kiến)

### M1. Private CA và server certificate (R1; hỗ trợ R5)

- [ ] Dùng OpenSSL tạo RSA private key CA và CA certificate tự ký, `basicConstraints=CA:TRUE`, `keyUsage` phù hợp ký cert.
- [ ] Tạo RSA server private key (2048 bit) và CSR. CA ký `server.crt` hợp lệ, có `basicConstraints=CA:FALSE`, SAN `DNS:localhost`, `extendedKeyUsage=serverAuth` và key usage phù hợp.
- [ ] Tạo `expired.crt`: cùng CA, cùng server key, hostname `localhost`, thời hạn đã kết thúc. Dùng `openssl ca -config ... -startdate ... -enddate ...`; không chỉnh đồng hồ hệ thống. Tạo CA database/serial và cấu hình phù hợp khi dùng `openssl ca`; bảo đảm CA còn hạn tại ngày demo.
- [ ] Tạo `mismatched.crt`: cùng CA, cùng server key, còn hạn nhưng SAN `DNS:wrong.local`; không có định danh `localhost` hợp lệ. Không cố ý làm sai các điều kiện khác.
- [ ] Kiểm tra issuer, SAN, key usage, thời hạn, chuỗi tin cậy và key/cert khớp. Ví dụ dùng `openssl x509 -in certs/server.crt -noout -subject -issuer -dates -ext subjectAltName` và `openssl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname localhost certs/server.crt`. Hai cert lỗi phải thất bại đúng lý do khi xác minh với cùng CA/tên. Có thể kiểm tra chữ ký/ràng buộc riêng để cô lập điều kiện lỗi.
- [ ] Viết `scripts/generate_certs.sh` và `scripts/openssl.cnf` tái lập được trên Git Bash. Dùng đường dẫn tương đối từ gốc repo; nếu dùng `-subj` với giá trị dạng `/CN=...` và gặp chuyển đổi đường dẫn MSYS, dùng `MSYS2_ARG_CONV_EXCL='*'` hoặc cấu hình DN trong file CNF. Không tự thay bộ cert sau khi capture; nếu sinh lại, chạy lại toàn bộ test/capture liên quan.
- [ ] Bàn giao quy ước file, cách chạy script và `ca.crt` khi cần. Vĩnh tự sinh bộ chứng chỉ bằng script sau merge; không cần nhận private key CA từ Đức.

**Đầu ra:** script, OpenSSL config và bộ chứng chỉ tái lập được. **Nghiệm thu:** chứng chỉ hợp lệ verify OK; chứng chỉ expired và mismatch chỉ sai đúng điều kiện cần thử; bộ cert/key được server nạp thành công. Các kết quả xác minh TLS cuối cùng thuộc M5 của Vĩnh.

### M2. TLS Echo Server (R2)

- [ ] `socket` TCP bind/listen trên `127.0.0.1:8443` mặc định; cấu hình host/port qua CLI.
- [ ] Tạo `ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)`, nạp đúng cert/key theo `--cert`, hỗ trợ TLS 1.2 và 1.3 bằng minimum/maximum version.
- [ ] Nhận đủ một dòng, echo lại đúng dữ liệu; không giả định một `recv()` nhận đủ. Có timeout hợp lý, đóng socket đúng cách.
- [ ] Log phiên bản TLS/cipher suite, kết nối, echo và lỗi handshake; xử lý lỗi SSL/TCP và EOF từng connection để server không dừng vì một client lỗi. Cho phép nhiều kết nối tuần tự để benchmark; không cần multithreading.
- [ ] Kiểm thử độc lập bằng `openssl s_client` (mục 6.2) trước merge. Sau merge chạy cả client chính thức và hỗ trợ M5/M6.

**Đầu ra:** `server.py`. **Nghiệm thu:** TLS 1.2 và TLS 1.3 hoạt động; echo đúng; vẫn nhận được kết nối mới sau khi client lỗi hoặc ngắt kết nối.

### M3. Benchmark và so sánh handshake RTT (R6)

- [ ] Viết `benchmark.py` là một TLS client đo thời gian độc lập bằng thư viện chuẩn, không import `client.py` của Vĩnh; thống nhất cùng hợp đồng ở mục 3.2.
- [ ] Mỗi lần đo tạo context xác minh CA/hostname đúng cấu hình và TCP connection mới; wrap socket với `do_handshake_on_connect=False` trước khi bấm giờ. Đo `perf_counter()` ngay trước/sau `do_handshake()`. Không tính tạo context, TCP connect, echo hoặc đóng socket vào thời gian handshake.
- [ ] Không reuse session, kiểm tra `session_reused=False`; không dùng HelloRetryRequest/0-RTT cho phép so sánh full handshake thông thường. Dùng cùng máy, port, CA, chứng chỉ hợp lệ, hostname và điều kiện mạng; TLS 1.2 ECDHE + AEAD, TLS 1.3 ECDHE. Kiểm tra version/cipher thực tế; Vĩnh hỗ trợ đối chiếu capture xem có resumption/HRR hay không.
- [ ] Đo mặc định 30 lần thành công mỗi phiên bản (đề không quy định); có thể chạy vài lần warm-up không tính vào CSV. Tắt `SSLKEYLOGFILE` khi benchmark để tránh chi phí ghi key log; không capture benchmark nếu chỉ muốn đo thời gian. Nếu lỗi handshake, ghi lý do và báo lỗi thay vì tính như một mẫu thành công.
- [ ] Lưu CSV riêng theo phiên bản, tối thiểu `run,tls_version,cipher,session_reused,handshake_ms`. `--output` ghi vào file được chọn; không ghi đè kết quả của phiên bản còn lại. Lưu số liệu gốc, mean/median và điều kiện đo. Không điền số liệu giả.
- [ ] Đối chiếu số lượt truyền từ `tls12.pcapng` / `tls13.pcapng` do Vĩnh cung cấp. Không tính TCP 3-way handshake; đếm flight TLS thay vì đếm packet. Phân biệt số RTT, RTT mạng và thời gian handshake thực tế (còn có chi phí xử lý mật mã, xác minh, lập lịch…).

| Tiêu chí | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Full handshake thông thường trước client application data (không TCP) | 2 RTT | 1 RTT |
| Flight quan sát được | Điền từ capture | Điền từ capture |
| Số mẫu thành công | Điền thực tế | Điền thực tế |
| Mean handshake (ms) | Điền thực tế | Điền thực tế |
| Median handshake (ms) | Điền thực tế | Điền thực tế |

**Đầu ra:** `benchmark.py`, `results/handshake_tls12.csv`, `results/handshake_tls13.csv`, `results/handshake_comparison.md`. **Nghiệm thu:** có kết quả đo và so sánh 2 RTT/1 RTT theo capture; không khẳng định TLS 1.3 luôn nhanh gấp đôi. Localhost có độ trễ rất nhỏ nên chênh lệch có thể không rõ; ghi nhận giới hạn thay vì ép kết quả. Không bắt buộc thử LAN.

## 5. Vĩnh — 3 module (9 giờ dự kiến)

### M4. TLS Echo Client (R2; hỗ trợ R4/R5)

- [ ] Tạo TCP socket, context `ssl.create_default_context(cafile=...)` xác minh CA và hostname, dùng `server_hostname=localhost` theo mặc định. Không dùng `CERT_NONE`/tắt hostname verification.
- [ ] CLI theo mục 3.2, cố định TLS version (minimum = maximum), gửi một dòng UTF-8, nhận đủ echo đến newline và so sánh byte. Có timeout hợp lý; log thành công/thất bại, TLS version, cipher suite và dữ liệu gửi/nhận; trả exit code phù hợp.
- [ ] Hỗ trợ `SSLKEYLOGFILE` trước khi tạo context; `create_default_context()` có thể bật key logging từ biến môi trường trên bản Python/OpenSSL hỗ trợ. Nếu cần dùng `context.keylog_filename`, đọc chính biến đó để đúng yêu cầu đề; không tự ghi secrets khi biến không được thiết lập.
- [ ] Kiểm thử độc lập bằng `openssl s_server` trước merge (mục 6.3–6.4). Bàn giao CLI cho M2/M3, phối hợp test tích hợp TLS 1.2/1.3.

**Đầu ra:** `client.py`. **Nghiệm thu:** echo thành công, xác minh danh tính server, báo lỗi đúng khi cert không hợp lệ, xuất key log của phiên test khi được yêu cầu.

### M5. Kiểm thử certificate (R5)

- [ ] Viết `tests/test_certificates.py` hoặc script `unittest` chuẩn để gọi client/kiểm tra kết quả; có thể chạy từng server mode trước mỗi test hoặc điều phối server subprocess. Lưu exit code và log, không tính lỗi TCP timeout, version mismatch hoặc port chưa mở là lỗi certificate thành công.
- [ ] Dùng CA, hostname và TLS 1.3 giống nhau cho ba trường hợp trên server của Đức; chỉ thay cert mode. Không chỉnh giờ hệ thống hoặc thay chính sách trust.

| Test | Cert mode | Kết quả mong đợi |
| --- | --- | --- |
| TC01 | `valid` | Handshake và echo thành công, exit 0 |
| TC02 | `expired` | Client từ chối handshake với lý do certificate expired, exit khác 0 |
| TC03 | `mismatch` | Client từ chối handshake do hostname mismatch, exit khác 0 |

- [ ] Ghi nhận `ssl.SSLCertVerificationError` (ví dụ `verify_message`/`verify_code` nếu có), kết quả thực tế, ảnh/log minh chứng. Chạy baseline hợp lệ lại nếu cần xác nhận server vẫn hoạt động.

**Đầu ra:** `tests/test_certificates.py`, `results/certificate_tests.md`, `evidence/certificates/`. **Nghiệm thu:** ba test đúng kỳ vọng, lỗi xác minh TLS đúng nguyên nhân, không chỉ chứng minh kết nối bị thất bại.

### M6. Capture và giải mã TLS bằng Wireshark (R3, R4; hỗ trợ R6)

- [ ] Bắt đầu capture trên loopback trước khi client mở TCP; chạy riêng TLS 1.2 và TLS 1.3 với cert hợp lệ, ghi key log tương ứng theo mục 6.6.
- [ ] Lưu capture `tls12.pcapng`, `tls13.pcapng`; lọc `tcp.port == 8443`. Nếu chưa nhận diện TLS, dùng Decode As → TLS. Xác nhận version qua ServerHello/extension `supported_versions` (TLS 1.3), không suy ra từ legacy version.
- [ ] Xác định TCP handshake, ClientHello, ServerHello, các message nhìn thấy và record được bảo vệ. Đối chiếu full handshake TLS 1.2/1.3, nhóm message theo flight; cung cấp capture và nhận xét số RTT cho Đức. Phân biệt TLS 1.3 compatibility ChangeCipherSpec với bước đổi khóa thực sự của TLS 1.2.
- [ ] Mở cùng capture khi chưa nạp key log: không đọc được plaintext echo. Sau đó cấu hình Edit → Preferences → Protocols → TLS, chọn `(Pre)-Master-Secret log filename` (tên mục có thể thay đổi nhẹ) đúng file key log; mở/reload capture và Follow → TLS Stream để thấy nội dung echo đã giải mã. Với TLS 1.3 có thể thấy cả Certificate/CertificateVerify/Finished sau ServerHello khi có secrets.
- [ ] Lưu ảnh trước/sau từ cùng capture, chứng minh plaintext đúng dữ liệu gửi/nhận. Không nhúng secrets vào capture để commit; không công khai key log. Trước bước “chưa nạp key log”, xóa đường dẫn key log cũ khỏi Wireshark và mở lại capture; không dùng capture đã nhúng secrets.

**Đầu ra:** hai file capture và key log lưu cục bộ; `evidence/wireshark/` chứa minh chứng. **Nghiệm thu:** quan sát handshake hai phiên bản, giải mã đúng echo bằng key log tương ứng, giải thích khác nhau giữa 2 RTT và 1 RTT dựa trên các flight.

## 6. Phát triển độc lập, merge và chạy tích hợp

### 6.1. Quy trình Git đơn giản

1. Cả hai thống nhất mục 3, README khung, `.gitignore`, `.gitattributes` trên `main`. Mỗi người clone/pull và tạo branch của mình.
2. Đức triển khai M1 → M2 → M3; Vĩnh triển khai M4 → M5 (viết test, chạy cuối sau merge) → M6 (chuẩn bị thao tác capture/key log). Chỉ sửa file mình sở hữu, commit/push từng phần. Có thể dùng ngay bộ fixture độc lập ở mục 6.3; không cần đợi module bên kia.
3. Khi hoàn thành code và test độc lập, mở hai PR, review giao diện và merge vào `main`. Sau merge, hai người pull `main`, chạy bằng cùng bộ cert trên một máy, kiểm thử lại R1–R6. Đức làm benchmark kết quả chính thức; Vĩnh chạy test certificate/capture chính thức, bàn giao capture để Đức hoàn thiện bảng RTT.
4. Cập nhật README bằng lệnh đã kiểm thử, chốt kết quả, chuẩn bị demo. Không cần CI/CD hoặc quy trình Git phức tạp.

```bash
# Duc (Git Bash)
git switch main
git pull
git switch -c feature/server
# Code, test, git add <cac file cua Duc>, git commit ...
git push -u origin feature/server
```

```bash
# Vinh (Git Bash)
git switch main
git pull
git switch -c feature/client
# Code, test, git add <cac file cua Vinh>, git commit ...
git push -u origin feature/client
```

Không thể nghiệm thu end-to-end trước khi cả server/client và cert thực đã có. “Độc lập” nghĩa là mỗi người có thể phát triển và kiểm thử chức năng riêng bằng công cụ thay thế; các kết quả cuối cùng bắt buộc lấy từ hệ thống đã merge.

### 6.2. Đức kiểm thử server độc lập

Sau khi M1/M2 hoạt động, chạy Python server trong PowerShell:

```powershell
.\.venv\Scripts\python.exe server.py --tls 1.3 --cert valid
```

Mở Git Bash khác tại gốc repo:

```bash
openssl s_client -connect 127.0.0.1:8443 -servername localhost -verify_hostname localhost -verify_return_error -CAfile certs/ca.crt -tls1_3 -quiet
```

Gõ `Hello TLS` rồi Enter; server phải echo lại. Ctrl+C để thoát. Lặp lại với server `--tls 1.2` và `s_client -tls1_2`; kiểm tra đúng version trên log. Có thể chạy benchmark với server của Đức ngay khi M2 chạy ổn định, không đợi M4.

### 6.3. Vĩnh tạo fixture riêng và test client độc lập

Chỉ khi chưa có M1: dùng Git Bash tại gốc repo để tạo CA/server certificate test riêng, không commit `.dev-certs/`. Đây là dữ liệu phát triển tạm, không thay thế chứng chỉ chính thức của Đức. Các lệnh dùng đường dẫn tương đối để chạy trên Git Bash Windows.

```bash
mkdir -p .dev-certs
cd .dev-certs
MSYS2_ARG_CONV_EXCL='*' openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 30 -subj '/CN=Development CA' -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' -keyout ca.key -out ca.crt
MSYS2_ARG_CONV_EXCL='*' openssl req -new -newkey rsa:2048 -nodes -subj '/CN=localhost' -keyout server.key -out server.csr
cat > server.ext <<'EXT'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost
EXT
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial -days 30 -sha256 -extfile server.ext -out server.crt
openssl verify -CAfile ca.crt -purpose sslserver -verify_hostname localhost server.crt
cd ..
```

### 6.4. Vĩnh kiểm thử client với OpenSSL server

Git Bash 1 tại gốc repo:

```bash
openssl s_server -accept 127.0.0.1:8443 -cert .dev-certs/server.crt -key .dev-certs/server.key -tls1_3 -quiet
```

PowerShell 2 tại gốc repo:

```powershell
.\.venv\Scripts\python.exe client.py --tls 1.3 --ca .dev-certs/ca.crt --message "Hello TLS"
```

Khi thấy `Hello TLS` trong terminal `s_server`, gõ lại đúng `Hello TLS` và Enter trước khi hết timeout của client. **`s_server` ở chế độ này không tự động echo**; thao tác trả lời thủ công chỉ để kiểm thử luồng TLS và đọc/ghi của client. Không dùng `-rev` vì nó đảo chuỗi, không phải echo. Nếu terminal trả `\r\n` thay vì `\n`, chỉ đánh giá handshake/trao đổi dữ liệu ở test độc lập; xác minh echo byte-for-byte với Python server sau merge. Lặp lại TLS 1.2 bằng `-tls1_2` và `--tls 1.2`. Vĩnh cũng có thể thử capture/key log với fixture này; capture dùng để báo cáo phải chạy lại trên hệ thống chính thức.

### 6.5. Tạo chứng chỉ chính thức và chạy hệ thống đã merge

Git Bash tại gốc repo (script M1 phải hoàn thành):

```bash
bash scripts/generate_certs.sh
```

PowerShell 1 — server hợp lệ TLS 1.3:

```powershell
.\.venv\Scripts\python.exe server.py --tls 1.3 --cert valid
```

PowerShell 2 — client, không cần key log nếu chỉ test echo:

```powershell
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe client.py --tls 1.3 --message "Hello TLS"
```

Kỳ vọng server/client cùng ghi TLS 1.3; client nhận đúng `Hello TLS` và thành công. Dừng server bằng Ctrl+C, đổi cả hai lệnh thành `--tls 1.2`, chạy lại. Để kiểm thử chứng chỉ lỗi, lần lượt khởi động server `--tls 1.3 --cert expired` rồi `--cert mismatch`; dùng cùng lệnh client TLS 1.3 và giữ CA/hostname. Dừng server cũ trước khi chạy server mới trên cùng port. Kiểm tra exit code bằng `$LASTEXITCODE` ngay sau lệnh client. Chạy đủ TC01–TC03 và lưu kết quả.

### 6.6. Capture và giải mã (Vĩnh)

Ví dụ TLS 1.3, dùng server `valid` trên cổng 8443. Tạo thư mục `captures/` nếu thiếu. Bắt đầu Wireshark trên loopback **trước** khi chạy client, lọc hiển thị `tcp.port == 8443` sau khi capture.

```powershell
New-Item -ItemType Directory -Force -Path captures | Out-Null
# Dung file rieng cho tung capture, xoa key log cu neu dang thu lai phien nay
Remove-Item .\captures\tls13_keys.log -ErrorAction SilentlyContinue
$env:SSLKEYLOGFILE = "$PWD\captures\tls13_keys.log"
.\.venv\Scripts\python.exe client.py --tls 1.3 --message "Hello TLS"
Get-Item .\captures\tls13_keys.log
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
```

Dừng capture, lưu `captures/tls13.pcapng`. Không nạp secrets khi chụp ảnh trước giải mã. Trong Preferences → Protocols → TLS, nạp `tls13_keys.log` và reload capture; dùng Follow → TLS Stream hoặc xem phần decrypted data để đối chiếu plaintext. Lặp lại với server/client TLS 1.2 và đổi đồng thời tên file thành `tls12_keys.log`, `tls12.pcapng`. Giữ đúng cặp capture/key log; không ghi đè file của phiên cần dùng demo.

### 6.7. Benchmark (Đức)

Khởi động server hợp lệ TLS 1.2, rồi chạy PowerShell khác:

```powershell
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe benchmark.py --tls 1.2 --runs 30 --output results/handshake_tls12.csv
```

Dừng server 1.2 và khởi động server hợp lệ TLS 1.3 cùng host/port; chạy:

```powershell
.\.venv\Scripts\python.exe benchmark.py --tls 1.3 --runs 30 --output results/handshake_tls13.csv
```

Đối chiếu CSV và bảng kết quả với capture từ Vĩnh. Các lệnh Python trên đây là **giao diện cần triển khai**, chưa phải chương trình đã tồn tại; chỉ xác nhận hoàn thành sau khi chạy trên máy nhóm.

## 7. Kịch bản bảo vệ — 15 phút

### 7.1. 5 phút lý thuyết (mỗi người 2 phút 30 giây)

| Thời gian | Người | Nội dung |
| --- | --- | --- |
| 00:00–00:45 | Đức | TLS là gì, vị trí trên TCP, confidentiality / integrity / authentication |
| 00:45–01:30 | Đức | ECDHE: key share, shared secret, dẫn xuất khóa; vai trò xác thực |
| 01:30–02:30 | Đức | TLS 1.2 vs 1.3: 2 RTT / 1 RTT, điểm khác biệt chính |
| 02:30–03:30 | Vĩnh | Certificates, Private CA, PKI, hạn và hostname |
| 03:30–05:00 | Vĩnh | TLS 1.3 handshake: ClientHello, ServerHello, EE, Certificate, CertificateVerify, Finished hai phía, Application Data; bắt đầu mã hóa sau ServerHello |

Chuẩn bị khoảng 5 slide nội dung, theo 5 dòng trên; ưu tiên sơ đồ handshake và bảng so sánh. Không trình bày chi tiết toán đường cong elliptic hay thuật toán HKDF. Hai người tự làm slide phần mình và ghép lại, không thêm nội dung ngoài đề.

### 7.2. 5 phút demo (mỗi người 2 phút 30 giây)

| Thời gian tính từ đầu demo | Người | Thao tác / minh chứng |
| --- | --- | --- |
| 00:00–00:45 | Đức | R1: cho thấy script/lệnh OpenSSL và bộ Private CA + server certificate đã tạo; xem issuer, SAN, thời hạn. |
| 00:45–01:30 | Đức | R2: chạy server/client hợp lệ, gửi và nhận `Hello TLS`; xác nhận version và xác minh cert. |
| 01:30–02:30 | Đức | R6: mở bảng/CSV đã đo, chỉ ra 2 RTT/1 RTT trên sơ đồ hoặc capture, giải thích giới hạn thời gian localhost. |
| 02:30–03:15 | Vĩnh | R5: chạy client với expired và mismatch, cho thấy hai lỗi xác minh đúng; dùng baseline hợp lệ vừa demo để đối chiếu. |
| 03:15–04:00 | Vĩnh | R3: mở capture TLS 1.2/1.3 đã chuẩn bị, chỉ ra ClientHello/ServerHello và các flight. |
| 04:00–05:00 | Vĩnh | R4: mở capture không có key log (chưa đọc được echo), nạp đúng key log và hiển thị plaintext `Hello TLS`. |

**Chuẩn bị trước buổi demo:** dùng một máy Windows, repo đã merge, cert còn hạn ở ngày bảo vệ (trừ expired), server/client chạy được, kết quả benchmark thật, capture và key log đúng cặp, terminal/cửa sổ Wireshark mở sẵn. Chạy thử các lệnh và diễn tập có bấm giờ. Có thể khởi động trước 2 server lỗi ở port 8444/8445 để chuyển nhanh bằng `client.py --port 8444`/`8445` (cùng CA, hostname, TLS 1.3; chỉ đổi port demo, chứng chỉ vẫn là biến thử nghiệm chính); vẫn kiểm thử chính thức cả ba mode trên 8443. Nếu không muốn mở nhiều server, chuẩn bị lệnh restart. Giữ sẵn log/ảnh kết quả đã chạy để dự phòng nếu trục trặc. Không mất 5 phút tạo toàn bộ CA hay chạy lại 60 lượt benchmark; ưu tiên thao tác minh chứng có thể tái lập ngay khi được hỏi.

### 7.3. 5 phút hỏi đáp (cả hai)

Cả hai học toàn bộ HTML, gồm 5 chương, trắc nghiệm và 12 câu vấn đáp. Phải giải thích được cả module của mình và cách module bên kia hoạt động ở mức nguyên lý: ba mục tiêu bảo mật, ECDHE/forward secrecy, chứng chỉ và PKI, trình tự TLS 1.3, 2 RTT so với 1 RTT, hai lỗi certificate, key log và tại sao Wireshark giải mã được. Ai phụ trách module trả lời trước câu hỏi triển khai tương ứng; cả hai hỗ trợ khi cần. Không cố chia 5 phút hỏi đáp thành hai khoảng cứng vì giảng viên quyết định câu hỏi.

## 8. Checklist nghiệm thu cuối cùng

- [ ] R1 — Đức: Private CA, valid/expired/mismatch server certificate tạo được bằng OpenSSL, đúng cấu hình và thời hạn.
- [ ] R2 — Đức + Vĩnh: echo thành công với TLS 1.2 và TLS 1.3, xác minh server, đúng dữ liệu.
- [ ] R3 — Vĩnh: capture được handshake của cả hai phiên bản; chỉ ra flight và version chính xác.
- [ ] R4 — Vĩnh: minh chứng cùng capture trước/sau key log; đọc được plaintext echo.
- [ ] R5 — Vĩnh: valid pass, expired/mismatch bị từ chối đúng nguyên nhân; log/ảnh và bảng kết quả.
- [ ] R6 — Đức: có CSV, mean/median và so sánh flight/RTT dựa trên capture; ghi giới hạn localhost.
- [ ] Cả hai: clone/pull `main`, sinh cert, setup và chạy lại trên Windows native theo README; kiểm tra không commit secrets.
- [ ] Cả hai: chuẩn bị 5 phút lý thuyết, 5 phút demo, tập hỏi đáp; mỗi người có 2,5 phút trong từng phần lý thuyết/demo.

## 9. Giới hạn phạm vi và nguồn tham khảo

Chỉ thực hiện R1–R6. Không làm GUI, website/HTTPS server, database, mTLS, tấn công MITM thực tế, tự viết thuật toán mã hóa, session resumption/0-RTT, hệ thống thu hồi chứng chỉ, Docker, WSL, CI/CD hoặc benchmark CPU/RAM/throughput. Script, Git, README, ảnh minh chứng, số lần đo và chia thời gian là cách tổ chức để hoàn thành yêu cầu; không phải tính năng giảng viên yêu cầu thêm. Định dạng nộp slide/báo cáo tuân theo hướng dẫn riêng của giảng viên nếu có.

Nguồn theo đề: Kurose & Ross, *Computer Networking: A Top-Down Approach*, 8th ed., §8.6; [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html); Wireshark Lab: TLS; man openssl. Tra cứu khi thực hành: [Python 3.12 ssl](https://docs.python.org/3.12/library/ssl.html), [openssl ca](https://docs.openssl.org/3.5/man1/openssl-ca/), [openssl s_client](https://docs.openssl.org/3.5/man1/openssl-s_client/), [openssl s_server](https://docs.openssl.org/3.5/man1/openssl-s_server/), [Wireshark TLS](https://wiki.wireshark.org/TLS), [Wireshark loopback capture](https://wiki.wireshark.org/CaptureSetup/Loopback).
