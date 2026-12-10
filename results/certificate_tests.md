# Kiểm thử certificate (M5 — R5)

## Mục đích

Chứng minh client (`client.py`, M4) xác minh chứng chỉ server đúng cách: chấp
nhận chứng chỉ hợp lệ và **từ chối đúng nguyên nhân** chứng chỉ hết hạn
(`expired`) / sai tên (`mismatch`). Error TCP/TLS/echo không được tính là lỗi
certificate.

## Môi trường thực tế

- Lần chạy chính thức ngày **2026-12-10**, timestamp trong bốn log từ
  `2026-12-10T10:44:35+0700` đến `2026-12-10T10:44:37+0700`.
- Windows, Python **3.12.7** (`Python312/python.exe` trong các lệnh đã ghi log).
- Server chính thức `server.py`, bộ `certs/` đã có từ
  `scripts/generate_certs.sh`; không tạo lại chứng chỉ trong lần chạy này.
- TCP loopback `127.0.0.1:8443`, TLS `1.3`, SNI/tên xác minh `localhost`,
  CA `certs/ca.crt`, cùng cấu hình cho cả ba cert mode.
- TC01 và TC04 ghi nhận `TLSv1.3`, cipher `TLS_AES_256_GCM_SHA384`,
  peer subject `commonName=localhost`, SAN `DNS:localhost`.

## Cách chạy

Chạy tại gốc repo với bộ chứng chỉ chính thức hiện có:

```powershell
Get-ChildItem Env:TLS_TEST* | Remove-Item
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
$env:TLS_TEST_PORT = '8443'
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m unittest -v tests.test_certificates
```

Không đặt `TLS_TEST_EVIDENCE_DIR`, `TLS_TEST_SERVER`, `TLS_TEST_CA` hay
`TLS_TEST_TLS`: test dùng thư mục minh chứng mặc định `evidence/certificates/`,
`server.py`, `certs/ca.crt`, TLS `1.3`. Riêng `TLS_TEST_PORT=8443` thay cổng
test mặc định `8543` để kiểm thử hệ thống chính thức trên cổng yêu cầu.

## Kết quả TC01–TC04

Log chi tiết: `evidence/certificates/TCxx_<mode>.log` (timestamp, lệnh server/
client, exit code, stdout+stderr đầy đủ, output server).

| Test | Cert mode | Kỳ vọng | Kết quả thực tế | Đạt |
| --- | --- | --- | --- | --- |
| TC01 | `valid` | handshake + echo OK, exit 0 | `exit 0`, `RESULT=OK`, gửi/nhận `b'Hello TLS\n'`; không có dòng verify code/message | Đạt |
| TC02 | `expired` | từ chối, exit 4, mã lỗi hết hạn | `exit 4`, `verify_code=10`, `verify_message=certificate has expired` | Đạt |
| TC03 | `mismatch` | từ chối, exit 4, mã lỗi sai tên | `exit 4`, `verify_code=62`, `verify_message=Hostname mismatch, certificate is not valid for 'localhost'.` | Đạt |
| TC04 | `valid` | baseline vẫn chạy sau hai lần lỗi, exit 0 | `exit 0`, `RESULT=OK`, gửi/nhận `b'Hello TLS\n'`; không có dòng verify code/message | Đạt |

Tổng lần chạy trên: **4 test đạt, 0 lỗi, 0 thất bại, 0 skip**;
`Ran 4 tests in 2.861s`, `OK`, exit code của unittest **0**.

## Vì sao lỗi đúng nguyên nhân

- **TC02 `expired`:** [log TC02](../evidence/certificates/TC02_expired.log)
  ghi `return code: 4`, `RESULT=CERT_VERIFY`, `verify_code=10` và
  `verify_message=certificate has expired`.
- **TC03 `mismatch`:** [log TC03](../evidence/certificates/TC03_mismatch.log)
  ghi `return code: 4`, `RESULT=CERT_VERIFY`, `verify_code=62` và
  `verify_message=Hostname mismatch, certificate is not valid for 'localhost'.`.
- Hai lỗi được phân loại bằng exit code xác minh chứng chỉ **4**, không phải
  lỗi TCP/TLS/echo (3/5/6). TC04 gửi/nhận đúng echo sau TC02 và TC03 với cùng
  CA, hostname, phiên bản TLS và cổng.

## Lưu ý

Log server có `UNEXPECTED_EOF_WHILE_READING` ở kết nối probe TCP trước kết nối
TLS của client. TC01/TC04 còn ghi `shutdown error: [WinError 10054]` sau dòng
echo thành công. Kết luận đạt ở đây áp dụng cho xác minh chứng chỉ và echo
được test kiểm tra; không khẳng định đóng TLS sạch.
