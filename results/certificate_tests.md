# Kiểm thử certificate (M5 — R5)

## Mục đích

Chứng minh client (`client.py`, M4) xác minh chứng chỉ server đúng cách: chấp
nhận chứng chỉ hợp lệ và **từ chối đúng nguyên nhân** chứng chỉ hết hạn
(`expired`) / sai tên (`mismatch`). Error TCP/TLS/echo không được tính là lỗi
certificate.

## Môi trường thực tế

- Windows 11 Home Single Language (NT 10.0.26200.0)
- `py --version` → `Python 3.14.3`
- `ssl.OPENSSL_VERSION` → `OpenSSL 3.0.18 30 Sep 2025`
- `ssl.HAS_TLSv1_3` → `True`

## Cách chạy

Fixture phát triển hiện tại (`.dev-certs/`, dùng `dev_server.py` thay cho M2):

```powershell
$env:TLS_TEST_SERVER = ".dev-certs/dev_server.py"
$env:TLS_TEST_CA     = ".dev-certs/ca.crt"
py -m unittest -v tests.test_certificates
```

Sau khi merge hệ thống chính thức (M1 `scripts/generate_certs.sh` + M2
`server.py`), chạy:

```bash
bash scripts/generate_certs.sh
```

```powershell
.\.venv\Scripts\python.exe -m unittest -v tests.test_certificates
```

Mặc định test dùng cổng `8543` (biến `TLS_TEST_PORT`) và TLS `1.3`
(`TLS_TEST_TLS`) giống nhau cho cả ba cert mode. Nếu thiếu server script hoặc
CA, toàn bộ module được skip rõ ràng (`setUpModule`).

## Kết quả TC01–TC04

Log chi tiết: `evidence/certificates/TCxx_<mode>.log` (timestamp, lệnh server/
client, exit code, stdout+stderr đầy đủ, output server).

| Test | Cert mode | Kỳ vọng | Kết quả thực tế | Đạt |
| --- | --- | --- | --- | --- |
| TC01 | `valid` | handshake + echo OK, exit 0 | `exit 0`, `RESULT=OK`, echo `Hello TLS` | Đạt |
| TC02 | `expired` | từ chối, exit 4, mã lỗi hết hạn | `exit 4`, `verify_code=10`, `verify_message=certificate has expired` | Đạt |
| TC03 | `mismatch` | từ chối, exit 4, mã lỗi sai tên | `exit 4`, `verify_code=62`, `verify_message=Hostname mismatch, certificate is not valid for 'localhost'.` | Đạt |
| TC04 | `valid` | baseline vẫn chạy sau hai lần lỗi, exit 0 | `exit 0`, `RESULT=OK` | Đạt |

Tổng: `Ran 4 tests ... OK` (chạy bằng cả `py -m unittest -v tests.test_certificates`
và `py tests/test_certificates.py`).

## Vì sao lỗi đúng nguyên nhân

- **TC02 `expired` — `X509_V_ERR_CERT_HAS_EXPIRED` (10):** chứng chỉ được ký với
  `notAfter` ở quá khứ (2024-02-01) trong khi thời điểm chạy là 2026; OpenSSL so
  `notBefore`/`notAfter` với đồng hồ hiện tại nên báo `certificate has expired`.
  Không chỉnh giờ hệ thống — ngày hết hạn nằm ngay trong cert.
- **TC03 `mismatch` — `X509_V_ERR_HOSTNAME_MISMATCH` (62):** SAN của cert chỉ có
  `DNS:wrong.local`, không có `localhost`, trong khi client đặt
  `server_hostname=localhost`; quá trình kiểm tra tên không khớp nên báo
  `Hostname mismatch ...`.
- Cả hai cert lỗi đều do **cùng CA ký** với cert hợp lệ, nên chuỗi tin cậy vẫn
  đúng; lỗi chỉ đến từ đúng điều kiện cần thử (hạn dùng / tên), không phải do
  CA hay chain. TC04 hợp lệ lại sau hai lần lỗi chứng minh server và handshake
  vẫn hoạt động bình thường.

## Lưu ý

Kết quả hiện tại chạy trên fixture phát triển `.dev-certs/` và server thay thế;
phải chạy lại trên hệ thống đã merge (`server.py` + `scripts/generate_certs.sh`
của Đức) trước khi bảo vệ.
