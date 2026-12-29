# Hướng dẫn bảo vệ — Project 26 TLS

Bản tiếng Anh: [Defense_Guide_en.md](Defense_Guide_en.md); slide tiếng Anh: [TLS_Defense_en.pdf](slides/TLS_Defense_en.pdf).

| Người | MSSV | Phạm vi | Lý thuyết | Demo |
| --- | --- | --- | --- | --- |
| Lê Anh Đức | 202417112 | M1 Private CA, M2 server, M3 benchmark | 00:00–02:30 | 00:00–02:30 |
| Lê Đình Vĩnh | 202417221 | M4 client, M5 kiểm thử certificate, M6 Wireshark | 02:30–05:00 | 02:30–05:00 |

Buổi bảo vệ: 23/12/2026, offline. Thể thức: 5 phút lý thuyết, 5 phút demo, 5 phút hỏi đáp.

**Trạng thái:** phần của Đức là kịch bản đã có từ trước, lệnh đã chạy thử. Phần của Vĩnh do Đức soạn ngày 14/12/2026 theo phân công §7 và minh chứng M5/M6; các lệnh demo R5 đã chạy thử, còn thao tác Wireshark chưa. **Vĩnh cần review, sửa lời cho tự nhiên với mình và bấm giờ.** Mọi mốc thời gian bên dưới là mục tiêu, chưa phải kết quả diễn tập.

**Chạy lại ngày 17/12/2026** (Windows 11, Python 3.12.7, OpenSSL 3.0.15): mọi lệnh ở mục 3 chạy đúng như ghi; số frame và `supported_versions = 0x0304` khớp capture; key log giải mã được cả hai capture (kiểm bằng `tshark`). Các thao tác bấm trong giao diện Wireshark chưa chạy lại bằng tay. Một chỗ đã sửa: dòng log **phía server** khi client từ chối certificate không cố định (xem mục 3.2).

## 0. Việc còn phải làm trước 23/12

**Vĩnh**
- [ ] Review và sửa phần của Vĩnh trong file này (mục 2.2, 3.2, 4.2).
- [ ] Review slide 4–5 trong [docs/slides/TLS_Defense.pdf](slides/TLS_Defense.pdf).
- [ ] Chụp 7 ảnh PNG Wireshark theo [M6 §4](../evidence/wireshark/README.md#4-ảnh-chụp-wireshark-cần-làm-thủ-công-cho-demo), commit vào `evidence/wireshark/`.
- [ ] Tự tập lý thuyết 2:30 và demo 2:30 có bấm giờ, nhất là đoạn nạp key log trong Wireshark (mục 3.2).

**Đức**
- [ ] Tự tập lý thuyết 2:30 và demo 2:30 có bấm giờ; lượt đầu đọc notes, lượt sau chỉ nhìn từ khóa.

**Cả hai**
- [ ] Diễn tập trọn 15 phút trên đúng máy bảo vệ; kiểm tra capture/key log còn đủ và đúng cặp.
- [ ] Nếu đổi máy: sinh lại certificate, capture lại, cập nhật số frame trong file này.
- [ ] Học cả câu hỏi của người kia (mục 4); giảng viên có thể hỏi bất kỳ ai.
- [ ] Đối chiếu [nghiệm thu mới nhất](../results/acceptance_tests.md); giữ sẵn PDF, log, capture để dự phòng.

### Runbook từng bước

Mọi lệnh là PowerShell, chạy từ thư mục gốc repo (clone mới: `ComputerNetworkPrj`).

**Hôm trước (một lần)**

1. Mở PowerShell, `cd` vào thư mục gốc repo.
2. Kiểm tra môi trường:
   ```powershell
   python --version                                   # 3.12.x
   python -c "import ssl; print(ssl.OPENSSL_VERSION, ssl.HAS_TLSv1_3)"   # phải kết thúc bằng True
   Test-Path 'C:\Program Files\Git\mingw64\bin\openssl.exe'              # True (không thì Get-Command openssl)
   Get-NetTCPConnection -LocalPort 8443,8444,8445 -ErrorAction SilentlyContinue   # không được in ra gì
   ```
3. Chạy test tự động (khoảng 25 giây, mong đợi `OK (skipped=6)`): `python -m unittest`.
4. Kiểm tra `certs\` và `captures\` còn đủ; **không** chạy `scripts/generate_certs.sh` trước demo.
5. Mở slide: `start docs\slides\TLS_Defense.pdf` (tiếng Anh: `TLS_Defense_en.pdf`). Trang 1 bìa, 2–4 của Đức, 5–6 của Vĩnh, 7–10 phụ lục Wireshark (chỉ dự phòng).
6. Tập có bấm giờ: lý thuyết 2:30 và demo 2:30 mỗi người.

**Ngay trước buổi bảo vệ (khoảng 5 phút)**

1. Mở 3 cửa sổ PowerShell, mỗi cửa sổ một server (giữ mở), xem mục 1. Mỗi server in `[server] listening on 127.0.0.1:<port>, TLS 1.3, cert=<mode>`.
2. Mở cửa sổ thứ 4 để gõ lệnh, chạy hai dòng `$OpenSsl = ...` và `Remove-Item Env:SSLKEYLOGFILE ...` ở mục 1.
3. Wireshark: Edit → Preferences → Protocols → TLS → xóa `(Pre)-Master-Secret log filename`; File → Open `captures\tls13.pcapng`; filter `tcp.port == 8443`; copy sẵn đường dẫn `captures\tls13_keys.log` (Explorer → chuột phải → Copy as path, dán xong bỏ dấu ngoặc kép).
4. Mở slide toàn màn hình.

**Trong buổi bảo vệ — ai gõ gì**

| Mốc demo | Ai | Làm |
| --- | --- | --- |
| 00:00–00:45 | Đức | Cửa sổ 4: ba lệnh `openssl` (R1) |
| 00:45–01:30 | Đức | `python client.py --tls 1.3 --port 8443 --message "Hello TLS"`, rồi `$LASTEXITCODE` (R2) |
| 01:30–02:30 | Đức | Mở `results/handshake_comparison.md`; nếu cần hai dòng `Import-Csv` (R6) |
| 02:30–03:15 | Vĩnh | `python client.py --port 8444; $LASTEXITCODE`, rồi `--port 8445` (R5) |
| 03:15–04:00 | Vĩnh | Wireshark chưa có key log: frame 4 → 6 → 8 (R3) |
| 04:00–05:00 | Vĩnh | Wireshark: dán đường dẫn key log, xem frame 6, Follow TLS Stream ở frame 10 (R4) |

**Sau buổi bảo vệ:** Ctrl+C ở 3 cửa sổ server; không tắt tiến trình lạ.

**Build lại slide tiếng Anh** (MiKTeX cài theo user, thêm vào PATH cho phiên hiện tại):

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\MiKTeX\miktex\bin\x64;$env:Path"
Set-Location docs\slides\beamer
xelatex -interaction=nonstopmode -halt-on-error -file-line-error TLS_Defense_en.tex
xelatex -interaction=nonstopmode -halt-on-error -file-line-error TLS_Defense_en.tex
Move-Item -Force TLS_Defense_en.pdf ..\TLS_Defense_en.pdf
```

MiKTeX in nhiều dòng `maketfm did not succeed` về font Avant Garde; vô hại. Xem dòng `Output written on ... (10 pages)` và exit code.

## 1. Mở trước khi trình bày

- [Slide Beamer — PDF](slides/TLS_Defense.pdf), 16:9: một trang bìa, ba slide của Đức rồi hai slide của Vĩnh. [Nguồn LaTeX và cách build](slides/beamer/README.md); lời thoại ở mục 2 bên dưới.
- [Bảng benchmark](../results/handshake_comparison.md), hai CSV gốc và [bảng flight M6](../evidence/wireshark/README.md#2-các-flight-quan-sát-được).
- `certs/` và `captures/` hiện có. Không sinh lại trước demo vì capture đang gắn với bộ chứng chỉ này.

Kiểm tra trước buổi bảo vệ: Python 3.12, TLS 1.3 được hỗ trợ; ca/server cert còn hạn; port 8443–8445 trống; lab không cần Internet. Chạy thử cả TLS 1.2/1.3 và đối chiếu certificate/key log/capture trên đúng máy dùng trình bày.

### Terminal và cửa sổ mở sẵn (ngoài giờ demo)

```powershell
# Terminal 1 — server hợp lệ (Đức dùng)
python server.py --tls 1.3 --cert valid --port 8443
# Terminal 2 — server chứng chỉ hết hạn (Vĩnh dùng)
python server.py --tls 1.3 --cert expired --port 8444
# Terminal 3 — server sai hostname (Vĩnh dùng)
python server.py --tls 1.3 --cert mismatch --port 8445
```

Terminal 4 để chạy lệnh:

```powershell
$OpenSsl = 'C:\Program Files\Git\mingw64\bin\openssl.exe'
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
```

Đường dẫn OpenSSL trên là của máy phát triển; máy khác kiểm tra `Get-Command openssl` hoặc sửa biến này.

Wireshark: Edit → Preferences → Protocols → TLS, **xóa** đường dẫn `(Pre)-Master-Secret log filename`, OK. Sau đó File → Open `captures/tls13.pcapng`, display filter `tcp.port == 8443`. Copy sẵn đường dẫn tuyệt đối của `captures\tls13_keys.log` vào clipboard để dán nhanh ở mục 3.2.

Ba server dùng cùng CA, hostname `localhost` và TLS 1.3; chỉ khác certificate. Cổng 8444/8445 chỉ để chuyển nhanh khi demo; kiểm thử M5 chính thức chạy cả ba mode trên cùng một cổng.

## 2. Lời thoại lý thuyết — 5 phút, 5 slide

### 2.1. Đức (00:00–02:30)

#### Slide 1 — TLS bảo vệ dữ liệu trên TCP (00:00–00:45)

> Nhóm em minh họa TLS bằng một ứng dụng echo. Dữ liệu đi từ ứng dụng qua TLS rồi xuống TCP; đầu bên kia giải mã và trả lại nguyên thông điệp. TLS cung cấp ba thuộc tính: bí mật nội dung, phát hiện dữ liệu bị sửa đổi và xác thực đối tác. Trong lab, client xác thực server bằng chứng chỉ do Private CA ký; nhóm không triển khai chứng chỉ phía client. TCP cung cấp luồng byte tin cậy nhưng tự nó không có các cơ chế bảo mật này. Dữ liệu thử là Hello TLS, chạy trên loopback của cùng một máy.

Nhấn: **TLS nằm trên TCP; ba mục tiêu; xác thực server**. Chuyển trang lúc 00:45.

#### Slide 2 — ECDHE tạo bí mật, chữ ký xác thực server (00:45–01:30)

> Với ECDHE, client và server tạo cặp khóa tạm thời, trao đổi phần công khai rồi tính cùng một bí mật chung. Bí mật này không được gửi trực tiếp qua mạng. Trong TLS 1.3, HKDF và transcript được dùng để dẫn xuất các khóa cho từng chiều và giai đoạn. Chứng chỉ chứa public key xác thực, còn server dùng private key tương ứng ký CertificateVerify. Vì vậy khóa xác thực khác khóa ECDHE tạm thời. Khi dùng và hủy khóa tạm đúng cách, lộ private key xác thực về sau không tự giải mã được những phiên đã ghi trước đó: đó là forward secrecy.

Nhấn: **key share công khai; shared secret không truyền; ECDHE khác khóa chứng chỉ**. Chuyển trang lúc 01:30. Nội dung chữ ký CertificateVerify ở đây nói về TLS 1.3; TLS 1.2 ECDHE dùng chữ ký trên tham số ServerKeyExchange.

#### Slide 3 — TLS 1.3 giảm một vòng chờ mạng (01:30–02:30)

> Ở full handshake thông thường có ECDHE và xác thực server bằng chứng chỉ, TLS 1.2 cần hai vòng khứ hồi trước khi client gửi dữ liệu ứng dụng; TLS 1.3 cần một vòng, không tính TCP handshake. Capture của nhóm thấy bốn flight với TLS 1.2 và ba flight với TLS 1.3. Flight cuối của client 1.3 chứa Finished, sau đó client có thể gửi dữ liệu. Hai message NewSessionTicket là sau handshake nên không phải một vòng chờ bắt buộc. Nhóm đo 30 mẫu mỗi phiên bản, chỉ bấm giờ quanh do_handshake. Median lần lượt khoảng 2,464 và 2,084 mili giây. Kết quả trên localhost chịu chi phí xử lý và lập lịch, nên không thể kết luận TLS 1.3 luôn nhanh gấp đôi. Sau đây Vĩnh trình bày certificate và chi tiết handshake TLS 1.3.

Nhấn: **2 RTT / 1 RTT lấy từ trình tự flight; ms là thời gian thực đo khác RTT mạng**. Dừng lúc 02:30, bàn giao cho Vĩnh. Các số liệu dùng dấu phẩy thập phân khi nói; CSV/Python dùng dấu chấm.

### 2.2. Vĩnh (02:30–05:00) — bản nháp, Vĩnh review

#### Slide 4 — Certificate, Private CA và PKI (02:30–03:30)

Gợi ý slide: sơ đồ ba ô `ca.crt (tự ký) → ký → server.crt (SAN localhost)`, bên cạnh ba điều kiện client kiểm tra; bảng nhỏ valid / expired / mismatch.

> Câu hỏi đầu tiên là: làm sao client biết mình đang nói chuyện với đúng server? Server gửi certificate, trong đó có public key, tên miền trong SAN, thời hạn và chữ ký của CA. Client chỉ chấp nhận khi đủ ba điều kiện: chuỗi chữ ký dẫn về một CA mà client tin, certificate còn hạn, và tên trong SAN khớp tên client muốn kết nối. Trên Internet, CA gốc có sẵn trong hệ điều hành hoặc trình duyệt; trong lab, nhóm tự dựng Private CA và cấu hình client tin ca.crt. Ngoài certificate hợp lệ, nhóm có hai certificate lỗi do cùng CA ký, dùng cùng khóa server: expired chỉ hết hạn, mismatch chỉ sai tên, ghi wrong.local thay vì localhost. Vì chữ ký vẫn đúng, nếu client từ chối thì lý do chỉ có thể là thời hạn hoặc tên. Client của nhóm không bao giờ tắt bước kiểm tra này, vì đó là thứ ngăn kẻ khác giả mạo server.

Nhấn: **ba điều kiện: CA tin cậy, còn hạn, đúng tên; lỗi chỉ thay đúng một điều kiện**. Chuyển trang lúc 03:30.

#### Slide 5 — Handshake TLS 1.3 (03:30–05:00)

Gợi ý slide: sơ đồ client/server với 3 flight như trong capture, đánh dấu phần mã hóa `{...}` bắt đầu sau ServerHello.

> Đây là trình tự TLS 1.3 nhóm quan sát được trong capture. Client gửi ClientHello kèm key_share, tức là gửi sẵn phần công khai ECDHE để tiết kiệm một vòng, và extension supported_versions. Server trả ServerHello với key_share của mình. Từ lúc này hai bên đã tính được bí mật chung, nên mọi message sau ServerHello đều được mã hóa bằng handshake traffic key. Server gửi tiếp EncryptedExtensions, Certificate, CertificateVerify là chữ ký trên toàn bộ transcript để chứng minh server giữ private key, và Finished là mã xác thực chứng minh handshake không bị sửa. Client kiểm tra certificate, chữ ký và Finished, gửi Finished của mình rồi gửi dữ liệu ứng dụng ngay. Vì thế TLS 1.3 chỉ cần một RTT. Trong capture vẫn thấy ChangeCipherSpec, nhưng ở 1.3 đó chỉ là record để tương thích middlebox cũ, không đổi khóa. Phiên bản thật 0x0304 nằm trong supported_versions; trường legacy_version vẫn ghi 0x0303. Phần lý thuyết của nhóm đến đây là hết.

Nhấn: **mã hóa bắt đầu ngay sau ServerHello; CertificateVerify = chữ ký, Finished = toàn vẹn handshake; CCS ở 1.3 không đổi khóa**. Dừng lúc 05:00.

## 3. Demo — 5 phút

### 3.1. Đức (00:00–02:30)

#### 00:00–00:45 — R1: Private CA và certificate

```powershell
& $OpenSsl x509 -in certs/ca.crt -noout -subject -issuer
& $OpenSsl x509 -in certs/server.crt -noout -subject -issuer -dates -ext subjectAltName
& $OpenSsl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname localhost certs/server.crt
```

Nói: “Root CA của nhóm tự ký. Server certificate là chứng chỉ riêng do CA ký, có SAN localhost. Client tin ca.crt và kiểm tra chuỗi, thời hạn, tên. Verify ở đây trả OK.” Chỉ nhanh `scripts/generate_certs.sh` nếu được hỏi cách tạo. Không tạo lại toàn bộ CA trong 45 giây.

#### 00:45–01:30 — R2: echo hợp lệ

```powershell
python client.py --tls 1.3 --port 8443 --message "Hello TLS"
$LASTEXITCODE
```

Chỉ vào `TLSv1.3`, SAN `DNS:localhost`, `sent` bằng `received`, `RESULT=OK` và exit 0. Nói: “Client kết nối TCP đến 127.0.0.1 nhưng xác minh danh tính localhost. Cả hai phía ghim TLS version; client luôn bật kiểm tra CA và hostname.”

TLS 1.2 đã có test/capture; nếu giảng viên yêu cầu chạy trực tiếp, Ctrl+C server ở Terminal 1, đổi cả server và client thành `--tls 1.2`. Không cố chạy server thứ hai trên cùng port.

#### 01:30–02:30 — R6: benchmark và flight

Mở bảng [M3](../results/handshake_comparison.md#kết-quả-thực-đo). Chỉ 30 mẫu/phiên bản, session reused False, median 2.464000/2.083500 ms. Nếu cần xem CSV nhanh:

```powershell
Import-Csv results/handshake_tls12.csv | Select-Object -First 2
Import-Csv results/handshake_tls13.csv | Select-Object -First 2
```

Nói: “Mỗi mẫu mở connection và context mới, có ba warm-up ngoài CSV. Timer chỉ bao quanh do_handshake; không tính TCP connect hay echo. Từ capture chính thức, 1.2 có bốn flight, 1.3 có ba; không đếm ACK hay số packet thay cho RTT. Localhost có nhiễu nên nhóm không suy ra tốc độ gấp đôi từ lý thuyết.”

Minh chứng khi cần chỉ trực tiếp trong capture:

| | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Flight | frame 4 → 6 → 8 → 10 | frame 4 → 6 → 8 |
| Client application data | frame 12 | frame 10 |
| Echo | frame 14 | frame 16 |
| RTT TLS trước client gửi data | 2 | 1 |

Các frame này thuộc cặp capture chính thức ngày 10/12/2026; nếu capture lại thì tra frame mới. Bàn giao: “Vĩnh sẽ minh họa hai lỗi certificate, rồi mở capture trước và sau khi có key log.”

### 3.2. Vĩnh (02:30–05:00) — bản nháp, Vĩnh review

#### 02:30–03:15 — R5: certificate hết hạn và sai tên

```powershell
python client.py --port 8444; $LASTEXITCODE
python client.py --port 8445; $LASTEXITCODE
```

Output đã chạy thử ngày 14/12/2026:

```text
[client] verify_code=10 verify_message=certificate has expired
RESULT=CERT_VERIFY
4
[client] verify_code=62 verify_message=Hostname mismatch, certificate is not valid for 'localhost'.
RESULT=CERT_VERIFY
4
```

Nói: “Cùng CA, cùng hostname localhost, cùng TLS 1.3 như lần chạy hợp lệ Đức vừa làm; chỉ đổi certificate. Certificate hết hạn bị từ chối với mã 10, sai tên với mã 62. Client thoát mã 4, nghĩa là lỗi xác minh certificate, khác với lỗi TCP là 3 hay lỗi TLS khác là 5. Handshake dừng trước khi Hello TLS được gửi.” Nếu còn thời gian, chỉ Terminal 2/3, nhưng **đừng hứa một thông báo cụ thể**: dòng log phía server đổi theo từng lần chạy (`sslv3 alert certificate expired` / `bad certificate`, `EOF occurred in violation of protocol` hoặc `WinError 10054`). Câu an toàn: “server ghi một lỗi handshake vì client đóng kết nối”.

#### 03:15–04:00 — R3: capture handshake

Wireshark đang mở `captures/tls13.pcapng`, chưa có key log, filter `tcp.port == 8443`.

Chỉ lần lượt:
- Frame 1–3: TCP 3-way handshake, không tính vào RTT của TLS.
- Frame 4: Client Hello (SNI=localhost).
- Frame 6: Server Hello, Change Cipher Spec, rồi 4 record “Application Data”: đó là EncryptedExtensions, Certificate, CertificateVerify, Finished đã bị mã hóa.
- Frame 8: client gửi Change Cipher Spec và Finished (hiện là Application Data).
- Mở rộng Server Hello → Extension: supported_versions → `TLS 1.3 (0x0304)`.

Nói: “Ba flight 4, 6, 8 ứng với một RTT. Khi chưa có key log, Wireshark chỉ đọc được ClientHello và ServerHello; certificate của server đã bị mã hóa. Phiên bản 1.3 xác định qua supported_versions chứ không qua legacy_version.”

#### 04:00–05:00 — R4: giải mã bằng key log

1. Chọn frame 10 (client gửi dữ liệu): panel chi tiết chỉ có “Encrypted Application Data”.
2. Edit → Preferences → Protocols → TLS → `(Pre)-Master-Secret log filename`: dán đường dẫn `captures\tls13_keys.log`, OK. Nếu Wireshark không tự cập nhật thì View → Reload.
3. Frame 6 giờ hiện Certificate, CertificateVerify, Finished.
4. Chuột phải frame 10 → Follow → TLS Stream: thấy `Hello TLS` hai chiều.

Nói: “Cùng một file capture, trước và sau khi nạp key log. Client ghi secrets của phiên qua biến SSLKEYLOGFILE, Wireshark dùng chúng để dẫn xuất khóa. Đây không phải TLS bị phá: ai có key log thì giải mã được đúng phiên đó, nên key log thật phải giữ bí mật; repo chỉ kèm key log của phiên lab “Hello TLS” để mọi người mở lại được. Phần demo của nhóm kết thúc.”

Mẹo tiết kiệm thời gian (Vĩnh tự quyết): tạo hai Configuration Profile trong Wireshark, một không có key log và một đã điền `tls13_keys.log`; khi demo chỉ cần đổi profile ở góc dưới bên phải. Chưa thử trên máy nhóm.

Nếu Wireshark trục trặc: mở [tls13_no_keylog.txt](../evidence/wireshark/tls13_no_keylog.txt) và [tls13_with_keylog.txt](../evidence/wireshark/tls13_with_keylog.txt), hoặc ảnh PNG đã chụp, và nói rõ đây là kết quả đã chạy trước.

## 4. Câu hỏi cần trả lời được

Người phụ trách module trả lời trước; người kia bổ sung khi cần.

### 4.1. Đức

| Câu hỏi | Ý trả lời ngắn |
| --- | --- |
| Private CA khác server certificate tự ký thế nào? | Root CA tự ký và được client chủ động tin cậy; CA ký server certificate riêng. Server không tự nhiên được tin chỉ vì có một certificate. |
| CA có mã hóa dữ liệu echo không? | CA ký chứng chỉ để xác thực. Dữ liệu dùng khóa phiên đối xứng; CA không tham gia từng bản ghi. |
| RSA server key 2048 bit dùng để trao đổi secret? | Trong lab ECDHE, RSA dùng cho xác thực/chữ ký; ECDHE tính shared secret tạm thời. Không dùng RSA key transport. |
| Key share và public key trong certificate có giống nhau? | Khác vai trò và cặp khóa: key share ECDHE tạm thời; public key certificate gắn với private key xác thực. |
| Forward secrecy nghĩa là gì? | Lộ khóa xác thực dài hạn về sau không tự khôi phục khóa phiên cũ nếu ECDHE thực hiện đúng và khóa tạm đã hủy. Lộ key log phiên vẫn có thể giải mã phiên đó. |
| Tại sao loopback vẫn cần hostname localhost? | Địa chỉ TCP xác định nơi kết nối; SNI/tên kiểm tra xác định danh tính certificate. SAN hiện là DNS:localhost, không phải IP:127.0.0.1. |
| Vì sao pin minimum và maximum version? | Để mỗi phép thử đo đúng phiên bản yêu cầu, không âm thầm thương lượng phiên bản khác. |
| Vì sao một recv chưa chắc đủ một dòng? | TCP là luồng byte; dữ liệu có thể bị chia ở nhiều lần recv/TLS record. Server/client tích lũy đến newline. |
| Client lỗi có làm server dừng? | Server bắt lỗi theo connection rồi quay lại accept; có deadline/giới hạn dòng. Server vẫn tuần tự, chưa tối ưu phục vụ nhiều client đồng thời. |
| Cipher 1.3 có ghi RSA/ECDHE trong tên không? | Không. Suite 1.3 mô tả AEAD và hash; nhóm trao đổi khóa và thuật toán chữ ký được thương lượng riêng. |
| Vì sao 3 flight chỉ là 1 RTT? | Client gửi CH, nhận flight server sau một vòng, rồi gửi Finished và data; không phải chờ thêm một phản hồi server trước data. |
| NewSessionTicket có tính thêm RTT không? | Trong TLS 1.3 đó là message sau handshake; client có thể gửi data trước ticket. Lab không dùng resumption/0-RTT. |
| Số packet có bằng số flight không? | Không; một flight có thể gồm nhiều record/packet. Bỏ TCP handshake và ACK thuần rồi xét nhóm message theo hướng/chờ phản hồi. |
| Vì sao benchmark không tính TCP connect? | Mục tiêu so sánh riêng TLS handshake; timer đặt ngay trước/sau do_handshake. Tổng thời gian mở kết nối sẽ là đại lượng khác. |
| Vì sao dùng median bên cạnh mean? | Có mẫu ngoại lai 10.2762 ms trong TLS 1.2 kéo mean lên; median ít nhạy hơn. Chỉ một lần đo mỗi phiên bản nên không kết luận tổng quát. |
| Vì sao tắt SSLKEYLOGFILE khi benchmark? | Tránh chi phí ghi secrets làm thay đổi điều kiện đo; capture được làm ở phiên riêng. |
| Expired/mismatch vẫn do CA ký sao client từ chối? | Chữ ký CA chỉ là một điều kiện; hạn và tên cũng phải hợp lệ. M5 xác nhận lỗi cụ thể code 10/62, exit 4. |
| Wireshark giải mã được có nghĩa TLS bị phá không? | Endpoint đã xuất secrets đúng phiên qua key log; Wireshark dùng chúng để dẫn xuất khóa. Không phải khôi phục khóa từ capture đơn thuần. |

### 4.2. Vĩnh — bản nháp, Vĩnh review

| Câu hỏi | Ý trả lời ngắn |
| --- | --- |
| Client xác minh certificate ở đâu trong code? | `ssl.create_default_context(cafile=...)` bật `CERT_REQUIRED` và `check_hostname`; `server_hostname=localhost` dùng cho cả SNI và kiểm tra tên. Không có chỗ nào tắt kiểm tra. |
| Vì sao mismatch báo lỗi dù CN có thể đúng? | Python/OpenSSL so khớp tên với SAN; cert mismatch chỉ có `DNS:wrong.local`. Mã lỗi 62 là hostname mismatch. |
| Client phân biệt lỗi certificate với lỗi khác thế nào? | Bắt `ssl.SSLCertVerificationError` riêng, in `verify_code`/`verify_message`, `RESULT=CERT_VERIFY`, exit 4. TCP lỗi là exit 3, TLS khác là 5, echo sai là 6. Test M5 không tính lỗi TCP/version là lỗi certificate thành công. |
| Server biết client từ chối không? | Client gửi alert và server thường ghi lỗi handshake, nhưng nội dung thay đổi theo lần chạy (`sslv3 alert certificate expired`, `bad certificate`, `EOF occurred in violation of protocol` hoặc `WinError 10054`); không dựa vào một thông báo cố định. |
| Vì sao không chỉnh đồng hồ máy để tạo cert hết hạn? | Cert expired được CA ký với ngày kết thúc trong quá khứ; đổi đồng hồ sẽ ảnh hưởng cả CA và các cert khác, làm thí nghiệm không còn chỉ thay một điều kiện. |
| Bắt gói loopback trên Windows thế nào? | Gói 127.0.0.1 không đi qua card mạng; Npcap cung cấp interface `Adapter for loopback traffic capture`. Bắt đầu capture trước khi client mở TCP. |
| Làm sao biết capture là TLS 1.3? | Extension `supported_versions` trong ServerHello là 0x0304; `legacy_version` luôn 0x0303 nên không dùng để kết luận. |
| ChangeCipherSpec trong TLS 1.3 làm gì? | Chỉ là record tương thích middlebox (RFC 8446 §D.4), không đổi khóa. Ở TLS 1.2 nó mới là bước chuyển sang khóa mới. |
| Vì sao không có key log vẫn đọc được certificate TLS 1.2 nhưng không đọc được ở 1.3? | TLS 1.2 gửi Certificate trước ChangeCipherSpec nên ở dạng rõ; TLS 1.3 mã hóa mọi thứ sau ServerHello. |
| Key log chứa gì? | TLS 1.3: các traffic secret handshake và application theo client random; TLS 1.2: master secret theo client random. Wireshark dẫn xuất khóa từ đó. |
| Có private key của server có giải mã được capture không? | Không, vì trao đổi khóa là ECDHE; private key RSA chỉ dùng để ký. Cần secrets của phiên (key log). |
| Key log có làm mất forward secrecy? | Forward secrecy bảo vệ khi lộ khóa dài hạn. Key log là secrets của chính phiên đó nên ai có nó giải mã được phiên đó; vì vậy key log thật phải giữ bí mật. Repo chỉ cố ý kèm key log của phiên lab “Hello TLS”. |
| NewSessionTicket mã hóa bằng khóa nào? | Application traffic key, vì nó là message sau handshake (RFC 8446 §4.6). |

Nguồn đối chiếu: [RFC 8446 §2, §4.4, §7.1](https://www.rfc-editor.org/rfc/rfc8446.html), [RFC 5246 §7.3](https://www.rfc-editor.org/rfc/rfc5246.html#section-7.3), [Python 3.12 ssl](https://docs.python.org/3.12/library/ssl.html). Cả hai học toàn bộ [Learning Hub](../theory/TLS_Learning_Hub.html).

## 5. Dự phòng

| Tình huống | Thao tác |
| --- | --- |
| Port 8443–8445 đang dùng | Kiểm tra terminal server cũ và dừng đúng tiến trình của nhóm; khởi động lại. Không tắt tiến trình không xác định. |
| `RESULT=TCP` | Kiểm tra server/port; đây không phải lỗi xác minh certificate. |
| TLS version không khớp | Đặt cùng `--tls` ở cả server/client. |
| Không mở được PowerPoint | Mở PDF cùng bộ slide; lời thoại có trong tài liệu này. |
| Demo trực tiếp gặp lỗi | Dùng log/CSV/capture đã lưu, nói rõ đây là kết quả đã chạy trước; không mô tả như lần chạy trực tiếp vừa thành công. |
| Không thấy plaintext trong Wireshark | Kiểm tra đúng cặp capture/key log, Decode As TLS và Follow TLS Stream theo README M6. |
| Wireshark vẫn giải mã ở bước “trước key log” | Đường dẫn key log cũ còn trong Preferences; xóa rồi mở lại capture. |
