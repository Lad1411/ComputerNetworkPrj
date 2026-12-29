# Project 26 — Transport Layer Security

Lab TLS trên Windows native: Private CA bằng OpenSSL, TLS echo server/client bằng Python, kiểm thử chứng chỉ, capture/giải mã Wireshark và so sánh full handshake TLS 1.2/1.3.

| Thành viên | Phần phụ trách |
| --- | --- |
| Lê Anh Đức — 202417112 | M1: CA/certificate; M2: server; M3: benchmark |
| Lê Đình Vĩnh — 202417221 | M4: client; M5: certificate tests; M6: Wireshark |

## 1. Trạng thái và tài liệu

Code M1–M6 đã merge vào `main` qua [PR #1](https://github.com/Lad1411/ComputerNetworkPrj/pull/1), [PR #2](https://github.com/Lad1411/ComputerNetworkPrj/pull/2); minh chứng chính thức sau tích hợp qua [PR #3](https://github.com/Lad1411/ComputerNetworkPrj/pull/3).

- [Kết quả kiểm thử nghiệm thu mới nhất](results/acceptance_tests.md): số test, môi trường, phạm vi và log.
- [Kết quả certificate M5](results/certificate_tests.md): valid/expired/mismatch và mã xác minh.
- [Benchmark M3](results/handshake_comparison.md): 30 mẫu/phiên bản, mean/median, flight và giới hạn localhost.
- [Minh chứng Wireshark M6](evidence/wireshark/README.md): capture chính thức, trước/sau key log, hướng dẫn chụp ảnh.
- [Slide bảo vệ cả nhóm — PDF](docs/slides/TLS_Defense.pdf) · [Nguồn Beamer và cách build](docs/slides/beamer/README.md) · [Hướng dẫn bảo vệ cả nhóm](docs/Defense_Guide.md).
- [Học lý thuyết](theory/TLS_Learning_Hub.html) · [Phân công và kế hoạch](docs/TLS_Project_Work_assignment.md).

Các checkbox trong tài liệu phân công là kế hoạch ban đầu; xem báo cáo và log để xác định kết quả thực tế. Ảnh Wireshark thủ công của M6 và việc diễn tập trên máy bảo vệ vẫn cần hai thành viên hoàn tất.

## 2. Chuẩn bị Windows

Cần Python 3.12.x có TLS 1.3, Git for Windows/OpenSSL CLI 3.x. Riêng capture cần Wireshark 4.x và Npcap với interface loopback. Không cần Docker, WSL, database hay package Python ngoài thư viện chuẩn để chạy lab/test.

Máy đã kiểm tra: Python 3.12.7, OpenSSL liên kết Python 3.0.15, OpenSSL CLI 3.5.4, Wireshark 4.6.9. Bản OpenSSL CLI có thể khác bản Python sử dụng.

Máy mới, clone rồi mở PowerShell tại gốc repo:

```powershell
git clone https://github.com/Lad1411/ComputerNetworkPrj.git
cd ComputerNetworkPrj
python --version
python -c "import ssl; print(ssl.OPENSSL_VERSION); print(ssl.HAS_TLSv1_3)"
git --version
```

Python cần đúng 3.12.x và dòng cuối của lệnh SSL là `True`. Nếu chỉ có launcher `py`, thay `python` bằng `py -3.12` trong các lệnh Python. Venv là tùy chọn; nếu dùng, thay `python` bằng `.\.venv\Scripts\python.exe`.

Git Bash tại cùng thư mục:

```bash
openssl version
# Chỉ chạy khi máy chưa có certs/server.key (bản vừa clone):
bash scripts/generate_certs.sh --force
```

Repo chỉ có các file `.crt`, không có khóa riêng, nên bản vừa clone phải chạy bước này thì `server.py` mới khởi động được; `--force` cần thiết vì `certs/` đã tồn tại. Capture và key log có sẵn vẫn giải mã được sau khi tạo lại.

Script tạo `ca.crt`, `server.crt`, `expired.crt`, `mismatched.crt` và khóa cục bộ. `server.crt` có SAN `DNS:localhost`; expired chỉ hết hạn, mismatch chỉ sai tên `DNS:wrong.local`. Cùng CA và server key được dùng cho cả ba trường hợp. Script tự verify và từ chối khi `certs/` đã tồn tại. Tùy chọn `--force` thay bộ khóa/chứng chỉ; sau đó phải chạy lại test. Máy đang có đủ `certs/server.key` và bộ cert/capture demo thì giữ bộ hiện có.

## 3. Chạy echo TLS 1.3 và 1.2

PowerShell 1 — giữ server chạy:

```powershell
python server.py --tls 1.3 --cert valid --port 8443
```

PowerShell 2:

```powershell
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
python client.py --tls 1.3 --port 8443 --message "Hello TLS"
$LASTEXITCODE
```

Kỳ vọng: `TLSv1.3`, peer SAN `DNS:localhost`, sent/received cùng `b'Hello TLS\n'`, `RESULT=OK`, exit code `0`.

Ctrl+C dừng server, đổi cả hai phía sang TLS 1.2:

```powershell
# Terminal 1:
python server.py --tls 1.2 --cert valid --port 8443
# Terminal 2:
python client.py --tls 1.2 --port 8443 --message "Hello TLS"
```

Kỳ vọng `TLSv1.2`, cipher ECDHE + AES-GCM và echo đúng. Các lệnh ở hai terminal phải dùng cùng TLS version.

| Tham số | Mặc định / ý nghĩa |
| --- | --- |
| TCP host / port | `127.0.0.1:8443` |
| SNI / hostname xác minh | `localhost`; độc lập với địa chỉ TCP |
| CA phía client/benchmark | `certs/ca.crt` |
| `server.py --cert` | `valid`, `expired`, `mismatch` |
| `--tls` | `1.2`, `1.3`; ghim cả min/max |
| Echo | Một dòng UTF-8 kết thúc bằng newline; so sánh nguyên byte |

Server phục vụ tuần tự, có deadline đọc dòng 5 giây và giới hạn dòng 64 KiB. Một kết nối lỗi không kết thúc vòng accept. Đây là lab một dòng/kết nối, không phải dịch vụ production.

## 4. Kiểm thử chứng chỉ lỗi

Dừng server cũ trên 8443. Giữ cùng CA, hostname và TLS 1.3; chỉ đổi cert mode:

```powershell
# Terminal 1: thử expired trước; Ctrl+C rồi thử mismatch.
python server.py --tls 1.3 --cert expired --port 8443
# python server.py --tls 1.3 --cert mismatch --port 8443

# Terminal 2: cùng lệnh cho cả hai mode.
python client.py --tls 1.3 --port 8443 --message "Hello TLS"
$LASTEXITCODE
```

| Mode | Kết quả mong đợi |
| --- | --- |
| `valid` | `RESULT=OK`, exit 0 |
| `expired` | `RESULT=CERT_VERIFY`, exit 4, verify code 10 |
| `mismatch` | `RESULT=CERT_VERIFY`, exit 4, verify code 62 |

Client phân biệt exit code `2` cấu hình, `3` TCP, `4` certificate, `5` TLS và `6` echo. TCP timeout hoặc khác TLS version không được tính là certificate test đạt.

## 5. Chạy bộ test tự động

PowerShell tại gốc repo, với cert chính thức đã có. Đoạn này đặt OpenSSL trong PATH của terminal nếu máy dùng Git for Windows ở vị trí mặc định:

```powershell
$env:PATH = "C:\Program Files\Git\mingw64\bin;$env:PATH"
openssl version
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
Get-ChildItem Env:TLS_TEST* | Remove-Item
Remove-Item Env:TLS_SERVER_TEST_PORT -ErrorAction SilentlyContinue
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONIOENCODING = 'utf-8'
New-Item -ItemType Directory -Force -Path .validation\temp | Out-Null
$env:TEMP = (Resolve-Path .validation\temp).Path
$env:TMP = $env:TEMP
$env:TLS_TEST_EVIDENCE_DIR = '.validation/certificates'
python -B -m unittest -v tests.test_server tests.test_certificates
$LASTEXITCODE
```

Kỳ vọng **25 test, 0 failure/error/skip**, exit 0. Suite dùng loopback port `8743` (M1–M3), `8543` (M5), và kiểm tra kết nối thất bại ở `8744`; để trống cả ba cổng. M5 ghi log thử vào `.validation/certificates`, giữ nguyên minh chứng chính thức cũ. Cấu hình `TEMP`/`TMP` chỉ áp dụng terminal hiện tại.

Nếu lỗi `PermissionError` khi mở `server.log` trong thư mục tạm, cần chạy từ terminal/môi trường cho phép tạo và ghi file con. Lỗi này chưa đánh giá được chức năng server. Nếu OpenSSL không có trong PATH, lớp M1 bị skip; chưa đủ nghiệm thu toàn bộ.

## 6. Benchmark handshake

Có sẵn [CSV TLS 1.2](results/handshake_tls12.csv), [CSV TLS 1.3](results/handshake_tls13.csv) và [báo cáo](results/handshake_comparison.md). Kết quả đo ngày 10/12/2026:

| | TLS 1.2 | TLS 1.3 |
| --- | ---: | ---: |
| Mẫu thành công | 30 | 30 |
| Mean (ms) | 2.747313 | 2.233373 |
| Median (ms) | 2.464000 | 2.083500 |
| Flight trước client application data | 4 | 3 |
| RTT TLS trước client application data | 2 | 1 |

Để đo lại mà giữ CSV gốc, dùng file mới. Tắt capture/Wireshark đang bắt gói, bỏ key logging và dừng server trước khi chuyển phiên bản:

```powershell
# Terminal 1:
python server.py --tls 1.2 --cert valid --port 8443
# Terminal 2:
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
python benchmark.py --tls 1.2 --runs 30 --output .validation/handshake_tls12.csv

# Dừng server 1.2, khởi động server 1.3 ở terminal 1:
# python server.py --tls 1.3 --cert valid --port 8443
# Terminal 2 sau khi server 1.3 sẵn sàng:
# python benchmark.py --tls 1.3 --runs 30 --output .validation/handshake_tls13.csv
```

Mỗi mẫu là TCP connection/context mới, full handshake, `session_reused=False`; có 3 warm-up không ghi CSV. Chỉ đo quanh `do_handshake()`, loại TCP connect/context creation/echo khỏi khoảng đo. `benchmark.py` chủ động bỏ `SSLKEYLOGFILE`. Số RTT lấy từ flight trong capture, không suy ra từ ms. Trên localhost, chi phí CPU và lập lịch có thể chi phối; số đo không chứng minh TLS 1.3 luôn nhanh gấp đôi.

## 7. Capture và giải mã Wireshark

Kiểm tra loopback:

```powershell
& 'C:\Program Files\Wireshark\dumpcap.exe' -D
```

Cần thấy `\Device\NPF_Loopback` / `Adapter for loopback traffic capture`. Chạy server `valid` TLS 1.3 ở terminal 1, rồi terminal 2:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\capture_tls.ps1 -Tls 1.3 -Python python
```

Dừng server 1.3, khởi động server 1.2 rồi chạy script với `-Tls 1.2`. Script thay file capture/key log và text tương ứng phiên bản đó; giữ bản demo trước khi chủ động capture lại. Nếu dùng launcher `py` hoặc venv, truyền đường dẫn executable phù hợp qua `-Python`.

Mở `captures/tls13.pcapng` trong Wireshark, filter `tcp.port == 8443`. Trước ảnh chưa giải mã, xóa đường dẫn TLS key log trong Preferences và mở lại capture. Sau đó chọn đúng `captures/tls13_keys.log`, Follow → TLS Stream để thấy `Hello TLS` hai chiều. TLS 1.2 dùng đúng cặp file `tls12`. [Hướng dẫn M6](evidence/wireshark/README.md#4-ảnh-chụp-wireshark-cần-làm-thủ-công-cho-demo) liệt kê bảy ảnh cần chụp.

Bộ capture và key log demo ngày 10/12/2026 đi kèm `git clone` (chỉ chứa phiên lab `Hello TLS`); script ở trên sẽ ghi đè chúng, nên muốn giữ thì capture trong bản sao như bước R3 của [báo cáo](docs/report/TLS_Report.pdf). Không commit private key, và không commit key log hay capture nào khác. Chỉ dùng lưu lượng lab của nhóm.

## 8. Bảo vệ và cấu trúc repo

[Hướng dẫn bảo vệ](docs/Defense_Guide.md) có lời thoại và demo của Đức và Vĩnh (mỗi người 2 phút 30 giây mỗi phần), việc còn phải làm, lệnh copy/paste, câu hỏi dự kiến và phương án dự phòng. Kế hoạch nhóm: 5 phút lý thuyết + 5 phút demo + 5 phút hỏi đáp, ngày 23/12/2026 theo tài liệu phân công.

```text
server.py / client.py        TLS echo một dòng
benchmark.py                 Thời gian full handshake, CSV
scripts/generate_certs.sh     Sinh CA và ba server certificate
scripts/openssl.cnf           Cấu hình DN, SAN, extension
scripts/capture_tls.ps1       Capture loopback, key log, text minh chứng
scripts/delay_relay.py        Relay TCP thêm trễ (mặc định RTT 50 ms) cho benchmark
tests/                       Test M1–M3 và certificate M5
results/                     Báo cáo, CSV đo gốc
evidence/                    Log kiểm thử, text Wireshark
docs/slides/TLS_Defense.pdf   Slide cả nhóm: bìa + 5 slide lý thuyết
docs/slides/beamer/           Nguồn LaTeX Beamer, theme HUST và cách build
theory/                      Learning Hub mở offline
certs/ / captures/           File .crt và capture/key log demo có sẵn; khóa riêng không commit
```

Tham khảo giao thức: [RFC 8446 §2](https://www.rfc-editor.org/rfc/rfc8446.html#section-2), [RFC 5246 §7.3](https://www.rfc-editor.org/rfc/rfc5246.html#section-7.3), [Python 3.12 ssl](https://docs.python.org/3.12/library/ssl.html).
