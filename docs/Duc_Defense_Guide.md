# Hướng dẫn bảo vệ — Lê Anh Đức, 202417112

Phạm vi: M1 Private CA/certificate, M2 TLS echo server, M3 benchmark. Mốc theo kế hoạch nhóm: 23/12/2026. Phần Đức gồm **2 phút 30 giây lý thuyết + 2 phút 30 giây demo**; Vĩnh trình bày phần tiếp theo. Thời lượng dưới đây là kịch bản mục tiêu, chưa phải thời gian diễn tập thực tế.

## 1. Mở trước khi trình bày

- [Slide PowerPoint](slides/TLS_Duc.pptx) có speaker notes; [PDF](slides/TLS_Duc.pdf) để dự phòng. Ba trang này ghép trước hai trang của Vĩnh theo phân công.
- Hai terminal PowerShell tại gốc repo. Terminal 1 chạy server; terminal 2 chạy client hoặc lệnh xem certificate.
- [Bảng benchmark](../results/handshake_comparison.md), hai CSV gốc và [bảng flight M6](../evidence/wireshark/README.md#2-các-flight-quan-sát-được).
- `certs/` hiện có. Không sinh lại trước demo vì capture đang gắn với bộ chứng chỉ cũ.

Kiểm tra trước buổi bảo vệ: Python 3.12, TLS 1.3 được hỗ trợ; ca/server cert còn hạn; port 8443 trống; lab không cần Internet. Chạy thử cả TLS 1.2/1.3 và đối chiếu certificate/key log/capture trên đúng máy dùng trình bày. Máy mới phải tự sinh certificate rồi tạo capture mới.

## 2. Lời thoại lý thuyết — đúng thứ tự ba slide

### Slide 1 — TLS bảo vệ dữ liệu trên TCP (00:00–00:45)

> Nhóm em minh họa TLS bằng một ứng dụng echo. Dữ liệu đi từ ứng dụng qua TLS rồi xuống TCP; đầu bên kia giải mã và trả lại nguyên thông điệp. TLS cung cấp ba thuộc tính: bí mật nội dung, phát hiện dữ liệu bị sửa đổi và xác thực đối tác. Trong lab, client xác thực server bằng chứng chỉ do Private CA ký; nhóm không triển khai chứng chỉ phía client. TCP cung cấp luồng byte tin cậy nhưng tự nó không có các cơ chế bảo mật này. Dữ liệu thử là Hello TLS, chạy trên loopback của cùng một máy.

Nhấn: **TLS nằm trên TCP; ba mục tiêu; xác thực server**. Chuyển trang lúc 00:45.

### Slide 2 — ECDHE tạo bí mật, chữ ký xác thực server (00:45–01:30)

> Với ECDHE, client và server tạo cặp khóa tạm thời, trao đổi phần công khai rồi tính cùng một bí mật chung. Bí mật này không được gửi trực tiếp qua mạng. Trong TLS 1.3, HKDF và transcript được dùng để dẫn xuất các khóa cho từng chiều và giai đoạn. Chứng chỉ chứa public key xác thực, còn server dùng private key tương ứng ký CertificateVerify. Vì vậy khóa xác thực khác khóa ECDHE tạm thời. Khi dùng và hủy khóa tạm đúng cách, lộ private key xác thực về sau không tự giải mã được những phiên đã ghi trước đó: đó là forward secrecy.

Nhấn: **key share công khai; shared secret không truyền; ECDHE khác khóa chứng chỉ**. Chuyển trang lúc 01:30. Nội dung chữ ký CertificateVerify ở đây nói về TLS 1.3; TLS 1.2 ECDHE dùng chữ ký trên tham số ServerKeyExchange.

### Slide 3 — TLS 1.3 giảm một vòng chờ mạng (01:30–02:30)

> Ở full handshake thông thường có ECDHE và xác thực server bằng chứng chỉ, TLS 1.2 cần hai vòng khứ hồi trước khi client gửi dữ liệu ứng dụng; TLS 1.3 cần một vòng, không tính TCP handshake. Capture của nhóm thấy bốn flight với TLS 1.2 và ba flight với TLS 1.3. Flight cuối của client 1.3 chứa Finished, sau đó client có thể gửi dữ liệu. Hai message NewSessionTicket là sau handshake nên không phải một vòng chờ bắt buộc. Nhóm đo 30 mẫu mỗi phiên bản, chỉ bấm giờ quanh do_handshake. Median lần lượt khoảng 2,464 và 2,084 mili giây. Kết quả trên localhost chịu chi phí xử lý và lập lịch, nên không thể kết luận TLS 1.3 luôn nhanh gấp đôi. Sau đây Vĩnh trình bày certificate và chi tiết handshake TLS 1.3.

Nhấn: **2 RTT / 1 RTT lấy từ trình tự flight; ms là thời gian thực đo khác RTT mạng**. Dừng lúc 02:30, bàn giao cho Vĩnh. Các số liệu dùng dấu phẩy thập phân khi nói; CSV/Python dùng dấu chấm.

## 3. Demo phần Đức — 2 phút 30 giây

### Chuẩn bị ngoài giờ demo

Terminal 1 chạy sẵn:

```powershell
python server.py --tls 1.3 --cert valid --port 8443
```

Terminal 2 đặt đường dẫn OpenSSL của máy này:

```powershell
$OpenSsl = 'C:\Program Files\Git\mingw64\bin\openssl.exe'
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
```

Đường dẫn OpenSSL trên đã có trên máy phát triển; máy khác kiểm tra `Get-Command openssl` hoặc sửa biến này. Mở sẵn báo cáo benchmark; không chạy lại 60 mẫu trong phần demo.

### 00:00–00:45 — R1: Private CA và certificate

```powershell
& $OpenSsl x509 -in certs/ca.crt -noout -subject -issuer
& $OpenSsl x509 -in certs/server.crt -noout -subject -issuer -dates -ext subjectAltName
& $OpenSsl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname localhost certs/server.crt
```

Nói: “Root CA của nhóm tự ký. Server certificate là chứng chỉ riêng do CA ký, có SAN localhost. Client tin ca.crt và kiểm tra chuỗi, thời hạn, tên. Verify ở đây trả OK.” Chỉ nhanh `scripts/generate_certs.sh` nếu được hỏi cách tạo. Không tạo lại toàn bộ CA trong 45 giây.

### 00:45–01:30 — R2: echo hợp lệ

```powershell
python client.py --tls 1.3 --port 8443 --message "Hello TLS"
$LASTEXITCODE
```

Chỉ vào `TLSv1.3`, SAN `DNS:localhost`, `sent` bằng `received`, `RESULT=OK` và exit 0. Nói: “Client kết nối TCP đến 127.0.0.1 nhưng xác minh danh tính localhost. Cả hai phía ghim TLS version; client luôn bật kiểm tra CA và hostname.”

TLS 1.2 đã có test/capture; nếu giảng viên yêu cầu chạy trực tiếp, Ctrl+C server, đổi cả server và client thành `--tls 1.2`. Không cố chạy server thứ hai trên cùng port.

### 01:30–02:30 — R6: benchmark và flight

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

## 4. Câu hỏi Đức cần trả lời được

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

Nguồn đối chiếu: [RFC 8446 §2, §4.4, §7.1](https://www.rfc-editor.org/rfc/rfc8446.html), [RFC 5246 §7.3](https://www.rfc-editor.org/rfc/rfc5246.html#section-7.3), [Python 3.12 ssl](https://docs.python.org/3.12/library/ssl.html). Học toàn bộ [Learning Hub](../theory/TLS_Learning_Hub.html), gồm cả phần Vĩnh phụ trách.

## 5. Dự phòng và chốt trước buổi bảo vệ

| Tình huống | Thao tác |
| --- | --- |
| Port 8443 đang dùng | Kiểm tra terminal server cũ và dừng đúng tiến trình của nhóm; khởi động lại. Không tắt tiến trình không xác định. |
| `RESULT=TCP` | Kiểm tra server/port; đây không phải lỗi xác minh certificate. |
| TLS version không khớp | Đặt cùng `--tls` ở cả server/client. |
| Không mở được PowerPoint | Mở PDF cùng bộ slide; lời thoại có trong tài liệu này. |
| Demo trực tiếp gặp lỗi | Dùng log/CSV/capture đã lưu, nói rõ đây là kết quả đã chạy trước; không mô tả như lần chạy trực tiếp vừa thành công. |
| Không thấy plaintext trong Wireshark | Kiểm tra đúng cặp capture/key log, Decode As TLS và Follow TLS Stream theo README M6. |

- [ ] Ghép ba slide Đức với hai slide Vĩnh; thống nhất font/tỉ lệ 16:9 và lần chuyển người.
- [ ] Đức tự tập lý thuyết 2:30 và demo 2:30 có bấm giờ; lượt đầu đọc notes, lượt sau chỉ nhìn từ khóa.
- [ ] Hai người cùng diễn tập 15 phút trên đúng máy; kiểm tra capture/key log còn đủ và không nhầm phiên.
- [ ] Vĩnh chụp bảy ảnh Wireshark theo README M6; đưa vào bản trình bày chung khi cần.
- [ ] Đối chiếu [nghiệm thu mới nhất](../results/acceptance_tests.md), giữ sẵn log/PDF/capture và lệnh dự phòng.

Các bước tương tác, diễn tập và ghép phần của Vĩnh là việc cần thực hiện thực tế; tài liệu không ghi nhận chúng đã hoàn thành.
