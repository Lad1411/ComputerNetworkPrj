# Defense Guide — Project 26 TLS

English edition of [Defense_Guide.md](Defense_Guide.md) (Vietnamese). Slides: [TLS_Defense_en.pdf](slides/TLS_Defense_en.pdf).

| Person | Student ID | Scope | Theory | Demo |
| --- | --- | --- | --- | --- |
| Lê Anh Đức | 202417112 | M1 Private CA, M2 server, M3 benchmark | 00:00–02:30 | 00:00–02:30 |
| Lê Đình Vĩnh | 202417221 | M4 client, M5 certificate tests, M6 Wireshark | 02:30–05:00 | 02:30–05:00 |

Defense: 23/12/2026, in person. Format: 5 min theory, 5 min demo, 5 min Q&A.

**Status:** Đức's script was written earlier and its commands have been run. Vĩnh's part was drafted by Đức on 14/12/2026 from the work assignment (§7) and the M5/M6 evidence. **Vĩnh must review it, reword it to sound natural, and time it.** All timestamps below are targets, not rehearsal results.

**Re-verified 17/12/2026** (Windows 11, Python 3.12.7, OpenSSL 3.0.15): every command in §3 ran as written. The R5 and R2 outputs match, certificate and capture facts (frame numbers, `supported_versions = 0x0304`) match, and decrypting both captures with their key logs works (checked with `tshark`). The Wireshark GUI clicks were not re-run by hand. One correction: the *server-side* log line for a rejected certificate is not stable (see §3.2).

## 0. Step-by-step runbook (what to open and run)

All commands are PowerShell, run from the repo root (fresh clone: `ComputerNetworkPrj`).

### 0.1 The day before (once)

1. **Open PowerShell** and `cd` to the repo root.
2. **Check the environment:**
   ```powershell
   python --version                                   # 3.12.x
   python -c "import ssl; print(ssl.OPENSSL_VERSION, ssl.HAS_TLSv1_3)"   # must end in True
   Test-Path 'C:\Program Files\Git\mingw64\bin\openssl.exe'              # True (else: Get-Command openssl)
   Get-NetTCPConnection -LocalPort 8443,8444,8445 -ErrorAction SilentlyContinue   # must print nothing
   ```
3. **Run the automated tests (about 25 s, expect `OK (skipped=6)`):**
   ```powershell
   python -m unittest
   ```
4. **Check that `certs\` and `captures\` exist and are not regenerated.** Do not run `scripts/generate_certs.sh` before the demo: the captures belong to this certificate set.
5. **Open the slides:** `start docs\slides\TLS_Defense_en.pdf`. Page 1 is the cover, 2–4 are Đức's, 5–6 are Vĩnh's, 7–10 are the Wireshark appendix (backup only, not part of the 5 minutes).
6. **Rehearse with a stopwatch:** theory 2:30 each, demo 2:30 each (§2, §3).

### 0.2 Just before the defense (setup, about 5 minutes)

1. **Terminals 1–3, one PowerShell window each, from the repo root** (they must stay open):
   ```powershell
   python server.py --tls 1.3 --cert valid    --port 8443   # Terminal 1, valid certificate
   python server.py --tls 1.3 --cert expired  --port 8444   # Terminal 2, expired certificate
   python server.py --tls 1.3 --cert mismatch --port 8445   # Terminal 3, wrong hostname
   ```
   Each prints `[server] listening on 127.0.0.1:<port>, TLS 1.3, cert=<mode>`.
2. **Terminal 4 (the one you type in):**
   ```powershell
   # first: cd to the repo root
   $OpenSsl = 'C:\Program Files\Git\mingw64\bin\openssl.exe'
   Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
   ```
3. **Wireshark** (needs no admin rights because we open an existing file):
   1. Edit → Preferences → Protocols → TLS → clear `(Pre)-Master-Secret log filename` → OK.
   2. File → Open `captures\tls13.pcapng`.
   3. Display filter: `tcp.port == 8443`, Enter.
   4. Copy the absolute path of `captures\tls13_keys.log` to the clipboard (Explorer → right-click → Copy as path, then remove the quotes when pasting).
4. **Slides** in full screen on the first content page.

### 0.3 During the defense — who types what

| Time | Who | Do |
| --- | --- | --- |
| 00:00–05:00 | Đức, then Vĩnh | Theory: slides 2–4, then 5–6 (§2). Just click through. |
| Demo 00:00–00:45 | Đức | Terminal 4: the three `openssl` lines (R1). |
| Demo 00:45–01:30 | Đức | Terminal 4: `python client.py --tls 1.3 --port 8443 --message "Hello TLS"`, then `$LASTEXITCODE` (R2). |
| Demo 01:30–02:30 | Đức | Terminal 4: print the results table, then the first CSV rows (R6, §3.1). |
| Demo 02:30–03:15 | Vĩnh | Terminal 4: `python client.py --port 8444; $LASTEXITCODE`, then `--port 8445` (R5). |
| Demo 03:15–04:00 | Vĩnh | Wireshark, no key log yet: walk frames 4 → 6 → 8 (R3). |
| Demo 04:00–05:00 | Vĩnh | Wireshark: paste key log path, show frame 6, Follow TLS Stream on frame 10 (R4). |

### 0.4 After the defense

Press Ctrl+C in Terminals 1–3. Do not kill processes you do not recognize.

### 0.5 If you change the slides or the machine

- **Rebuild the English slides** (MiKTeX installed per user; add it to PATH for this session):
  ```powershell
  $env:Path = "$env:LOCALAPPDATA\Programs\MiKTeX\miktex\bin\x64;$env:Path"
  Set-Location docs\slides\beamer
  xelatex -interaction=nonstopmode -halt-on-error -file-line-error TLS_Defense_en.tex
  xelatex -interaction=nonstopmode -halt-on-error -file-line-error TLS_Defense_en.tex
  Move-Item -Force TLS_Defense_en.pdf ..\TLS_Defense_en.pdf
  ```
  MiKTeX prints many harmless `maketfm did not succeed` lines about Avant Garde; judge success by the `Output written on ... (10 pages)` line and the exit code.
- **New machine:** regenerate certificates, recapture both TLS versions, and update the frame numbers in §3.1 and §3.2.

## 1. Before you present

- [Beamer slides — PDF](slides/TLS_Defense_en.pdf), 16:9: one cover page, three slides by Đức, two by Vĩnh, then a four-page Wireshark appendix. [LaTeX source and build notes](slides/beamer/README.md). The script is in §2.
- [Benchmark table](../results/handshake_comparison.md), the two raw CSVs and the [M6 flight table](../evidence/wireshark/README.md#2-các-flight-quan-sát-được).
- `certs/` and `captures/` already exist. Do not regenerate them before the demo: the captures are tied to this certificate set.

Check before the defense: Python 3.12 with TLS 1.3 support; CA and server certificates still valid; ports 8443–8445 free; the lab needs no Internet. Run both TLS 1.2 and 1.3 and cross-check certificate, key log and capture on the machine you will present from.

### Terminals and windows to keep open (outside demo time)

```powershell
# Terminal 1 — valid-certificate server (Đức)
python server.py --tls 1.3 --cert valid --port 8443
# Terminal 2 — expired-certificate server (Vĩnh)
python server.py --tls 1.3 --cert expired --port 8444
# Terminal 3 — wrong-hostname server (Vĩnh)
python server.py --tls 1.3 --cert mismatch --port 8445
```

Terminal 4 runs the commands:

```powershell
$OpenSsl = 'C:\Program Files\Git\mingw64\bin\openssl.exe'
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
```

The OpenSSL path above is the development machine's; on another machine check `Get-Command openssl` or edit the variable.

Wireshark: Edit → Preferences → Protocols → TLS, **clear** the `(Pre)-Master-Secret log filename` path, OK. Then File → Open `captures/tls13.pcapng`, display filter `tcp.port == 8443`. Copy the absolute path of `captures\tls13_keys.log` to the clipboard so you can paste it quickly in §3.2.

The three servers share the same CA, the hostname `localhost` and TLS 1.3; only the certificate differs. Ports 8444/8445 exist only for quick switching during the demo; the official M5 tests run all three modes on one port.

## 2. Theory script — 5 minutes, 5 slides

### 2.1. Đức (00:00–02:30)

#### Slide 1 — TLS protects data over TCP (00:00–00:45)

> TLS sits on top of TCP: data goes from the application through TLS down to TCP. TCP gives a reliable byte stream but has none of the security mechanisms on its own. TLS provides three properties: confidentiality of the content, detection of tampered data, and authentication of the peer. Now the lab context: we illustrate TLS with an echo application; the other end decrypts the data and sends the same message back. The server holds server.key, the private key matching its certificate, and sends that certificate, signed by our Private CA, during the handshake. The client trusts only ca.crt, our CA's own certificate, so it accepts the server only if the certificate was signed by that CA and names localhost. Only the server is authenticated; we did not implement client certificates. The test data is "Hello TLS", over the loopback interface of a single machine.

Stress: **TLS sits on top of TCP; three goals; server authentication**. Move on at 00:45.

#### Slide 2 — ECDHE creates the secret; a signature authenticates the server (00:45–01:30)

> So where do the session keys come from? Not from server.key: that key only signs. The keys come from ECDHE: the client and server each create an ephemeral key pair, exchange the public parts, and compute the same shared secret. That secret is never sent over the network. In TLS 1.3, HKDF takes that secret plus a hash of the handshake messages, the transcript, and derives handshake keys, which encrypt the rest of the handshake, then application keys for the data, one per direction. Next, authentication: the server sends its certificate and signs the transcript hash with server.key in CertificateVerify, which proves it owns that certificate. So there are two different keys: the ephemeral ECDHE key creates the session keys, while server.key only proves identity. The ephemeral keys are thrown away after the session, so a server.key stolen later cannot decrypt traffic recorded earlier: that is forward secrecy.

Stress: **public key shares; the shared secret is not transmitted; ECDHE key is not the certificate key**. Move on at 01:30. The CertificateVerify signature described here is TLS 1.3; in TLS 1.2 ECDHE the signature covers the ServerKeyExchange parameters.

#### Slide 3 — TLS 1.3 saves one network round trip (01:30–02:30)

> Sending the key share right in ClientHello, as we just saw, also makes TLS 1.3 faster. In a normal full handshake with ECDHE and server authentication by certificate, TLS 1.2 needs two round trips before the client can send application data; TLS 1.3 needs one, not counting the TCP handshake. In TLS 1.2 the client must wait for the server's key exchange before sending its own, which costs an extra round trip: four flights. In TLS 1.3 the client's key share is already in ClientHello, so the server answers with everything in one flight, and the client sends Finished together with its data: three flights. The NewSessionTicket messages come after the handshake, so they are not a mandatory round trip. We show the measured times in the demo. Now Vĩnh will cover certificates and the TLS 1.3 handshake in detail.

Stress: **2 RTT / 1 RTT come from the flight sequence; TLS 1.3 saves the round trip by sending key_share in ClientHello**. Stop at 02:30 and hand over to Vĩnh. The measured medians belong to the demo (R6), not this slide.

### 2.2. Vĩnh (02:30–05:00) — draft, Vĩnh to review

#### Slide 4 — Certificate, Private CA and PKI (02:30–03:30)

Slide layout: three boxes `ca.crt (self-signed) → signs → server.crt (SAN localhost)`, next to the three conditions the client checks; a small valid / expired / mismatch table.

> The first question is: how does the client know it is talking to the right server? The server sends a certificate containing its public key, the domain name in the SAN, the validity period and the CA's signature. The client accepts it only if three conditions hold: the signature chain leads to a CA the client trusts, the certificate has not expired, and the name in the SAN matches the name the client wants to reach. On the Internet, root CAs ship with the operating system or browser; in the lab we built our own Private CA and configured the client to trust ca.crt. Besides the valid certificate we have two faulty certificates signed by the same CA and using the same server key: expired differs only in its end date, mismatch differs only in its name, which says wrong.local instead of localhost. Because the signature is still correct, if the client rejects them the only possible reasons are the validity period or the name. Our client never turns this check off, because it is what stops someone else from impersonating the server.

Stress: **three conditions: trusted CA, not expired, correct name; each faulty certificate changes exactly one**. Move on at 03:30.

#### Slide 5 — TLS 1.3 handshake (03:30–05:00)

Slide layout: client/server diagram with three flights as in the capture, marking where the encrypted `{...}` part starts after ServerHello.

> This is the TLS 1.3 sequence we observed in the capture. The client sends ClientHello with a key_share, meaning it sends its public ECDHE part up front to save a round trip, plus the supported_versions extension. The server replies with ServerHello carrying its own key_share. From this point both sides can compute the shared secret, so every message after ServerHello is encrypted with the handshake traffic key. The server then sends EncryptedExtensions, Certificate, CertificateVerify, which is a signature over the whole transcript proving the server holds the private key, and Finished, a MAC proving the handshake was not tampered with. The client checks the certificate, the signature and Finished, sends its own Finished, and then sends application data right away. That is why TLS 1.3 needs only one RTT. We still see ChangeCipherSpec in the capture, but in 1.3 it is just a record for compatibility with old middleboxes and does not change keys. The real version, 0x0304, is in supported_versions; the legacy_version field still says 0x0303. That is the end of our theory part.

Stress: **encryption starts right after ServerHello; CertificateVerify = signature, Finished = handshake integrity; CCS in 1.3 does not change keys**. Stop at 05:00.

## 3. Demo — 5 minutes

### 3.1. Đức (00:00–02:30)

Paste the commands one at a time into Terminal 4, then say the line under each. Before the demo starts (not timed), in the same Terminal 4:

```powershell
$OpenSsl = 'C:\Program Files\Git\mingw64\bin\openssl.exe'
Remove-Item Env:SSLKEYLOGFILE -ErrorAction SilentlyContinue
```

#### 00:00–00:45 — R1: Private CA and certificate

```powershell
& $OpenSsl x509 -in certs/ca.crt -noout -subject -issuer
```
Say: "This is our Private CA. Subject and issuer are the same, so the CA signed its own certificate: it is our root of trust."

```powershell
& $OpenSsl x509 -in certs/server.crt -noout -subject -issuer -dates -ext subjectAltName
```
Say: "This is the server certificate. It is issued by our CA, valid until December 2027, and its SAN is localhost: the name the client will check."

```powershell
& $OpenSsl verify -CAfile certs/ca.crt -purpose sslserver -verify_hostname localhost certs/server.crt
```
Say: "Now we check it the way our client does: trust only ca.crt, check the signature, the validity period and the name localhost. The result is OK."

Expected: CA `subject=` and `issuer=` both `CN=TLS Project Private CA`; server `subject=CN=localhost`, `issuer=CN=TLS Project Private CA`, valid 10 Dec 2026 to 10 Dec 2027, `DNS:localhost`; last line `certs/server.crt: OK`. Point to `scripts/generate_certs.sh` only if asked how the certificates were made; do not regenerate the CA during the demo.

#### 00:45–01:30 — R2: valid echo

```powershell
python client.py --tls 1.3 --port 8443 --message "Hello TLS"
```
Say: "The client connects to 127.0.0.1 port 8443 and verifies the server as localhost. The handshake uses TLS 1.3 with AES-256-GCM, which gives encryption and integrity. The peer SAN is localhost. We sent Hello TLS and received exactly the same line, so the result is OK."

```powershell
$LASTEXITCODE
```
Say: "Exit code 0 means success. The client never turns off certificate and hostname checks."

Expected: `tls.version(): TLSv1.3`, `tls.cipher(): TLS_AES_256_GCM_SHA384`, `peer SAN: DNS:localhost`, `sent` equals `received`, `RESULT=OK`, then `0`.

If the examiner asks for TLS 1.2 live: press Ctrl+C on the server in Terminal 1, then restart both the server and the client with `--tls 1.2` (checked on 17/12/2026: `TLSv1.2`, `RESULT=OK`). Do not try to run a second server on the same port.

#### 01:30–02:30 — R6: benchmark and flights

```powershell
(Get-Content -Encoding UTF8 results/handshake_comparison.md)[22..31]
```
Say: "This is our measurement: 30 full handshakes per version, no session resumption. The median is 2.464 milliseconds for TLS 1.2 and 2.084 for TLS 1.3. In our captures TLS 1.2 has four flights and TLS 1.3 has three, so two round trips against one."

```powershell
Import-Csv results/handshake_tls13.csv | Select-Object -First 2 | Format-Table
```
Say: "These are the raw samples. Every run opens a new connection, session_reused is False, and the timer wraps only do_handshake: no TCP connect and no echo. We also ran three warm-ups that are not in the CSV."

Say (closing, no command): "On localhost there is almost no network delay, so the time is mostly CPU work. That is why TLS 1.3 is faster here, but not twice as fast. Vĩnh will now demonstrate two certificate failures, then open the capture before and after loading the key log."

The table rows are labelled in Vietnamese; read the numbers, not the labels. If the file changes, adjust `[22..31]` so it prints the table again.

Evidence you can point to directly in the captures, if asked:

| | TLS 1.2 | TLS 1.3 |
| --- | --- | --- |
| Flights | frames 4 → 6 → 8 → 10 | frames 4 → 6 → 8 |
| Client application data | frame 12 | frame 10 |
| Echo | frame 14 | frame 16 |
| TLS RTTs before the client sends data | 2 | 1 |

These frames belong to the official capture pair of 10/12/2026 (re-checked 17/12/2026); if you recapture, look up the new frame numbers.

### 3.2. Vĩnh (02:30–05:00) — draft, Vĩnh to review

#### 02:30–03:15 — R5: expired and wrong-name certificates

```powershell
python client.py --port 8444; $LASTEXITCODE
python client.py --port 8445; $LASTEXITCODE
```

Output (run 14/12/2026 and again 17/12/2026, identical):

```text
[client] verify_code=10 verify_message=certificate has expired
RESULT=CERT_VERIFY
4
[client] verify_code=62 verify_message=Hostname mismatch, certificate is not valid for 'localhost'.
RESULT=CERT_VERIFY
4
```

The client also prints a longer `[client] error: certificate verification failed ...` line before these.

Say: "Same CA, same hostname localhost, same TLS 1.3 as the valid run Đức just did; only the certificate changes. The expired certificate is rejected with code 10, the wrong name with code 62. The client exits with code 4, meaning certificate verification failure, as opposed to 3 for a TCP error or 5 for another TLS error. The handshake stops before Hello TLS is sent." If there is time, point at Terminal 2/3, but **do not promise a specific message**: the server-side line varies between runs (`sslv3 alert certificate expired` / `bad certificate`, `EOF occurred in violation of protocol`, or `WinError 10054 ... forcibly closed`) depending on timing. Safe wording: "the server logs a handshake error because the client closed the connection."

#### 03:15–04:00 — R3: handshake capture

Wireshark has `captures/tls13.pcapng` open, no key log yet, filter `tcp.port == 8443`.

Point out in order:
- Frames 1–3: TCP 3-way handshake, not counted in the TLS RTT.
- Frame 4: Client Hello (SNI=localhost).
- Frame 6: Server Hello, Change Cipher Spec, then 4 "Application Data" records: these are EncryptedExtensions, Certificate, CertificateVerify and Finished, still encrypted.
- Frame 8: the client sends Change Cipher Spec and Finished (shown as Application Data).
- Expand Server Hello → Extension: supported_versions → `TLS 1.3 (0x0304)`.

Say: "Frames 4, 6, 8 are the three flights, one RTT. Without the key log Wireshark can read only ClientHello and ServerHello; the server's certificate is encrypted. We identify version 1.3 from supported_versions, not from legacy_version."

#### 04:00–05:00 — R4: decrypting with the key log

1. Select frame 10 (client sends data): the details pane shows only "Encrypted Application Data".
2. Edit → Preferences → Protocols → TLS → `(Pre)-Master-Secret log filename`: paste the path of `captures\tls13_keys.log`, OK. If Wireshark does not refresh by itself, View → Reload.
3. Frame 6 now shows Certificate, CertificateVerify, Finished (frame 8 shows Finished; frames 11 and 14 show New Session Ticket).
4. Right-click frame 10 → Follow → TLS Stream: `Hello TLS` in both directions.

Say: "The same capture file, before and after loading the key log. The client writes the session secrets through the SSLKEYLOGFILE variable, and Wireshark derives the keys from them. This is not TLS being broken: whoever has the key log can decrypt exactly that session, which is why a real key log must stay secret; our repo includes only the key logs of the "Hello TLS" lab sessions, so that anyone can reopen them. That ends our demo."

Time-saving tip (Vĩnh's call): create two Wireshark Configuration Profiles, one without a key log and one with `tls13_keys.log` filled in; during the demo just switch profile at the bottom right. Not tried on the team's machine.

If Wireshark misbehaves: open [tls13_no_keylog.txt](../evidence/wireshark/tls13_no_keylog.txt) and [tls13_with_keylog.txt](../evidence/wireshark/tls13_with_keylog.txt), or the PNG screenshots (also in the slide appendix, pages 7–10), and say clearly that these are results from an earlier run. Command-line equivalent, to check the key log is the right pair:

```powershell
& 'C:\Program Files\Wireshark\tshark.exe' -r captures/tls13.pcapng -o "tls.keylog_file:captures/tls13_keys.log" -Y "tcp.port==8443"
```

## 4. Questions you should be able to answer

The owner of a module answers first; the other adds if needed.

### 4.1. Đức

| Question | Short answer |
| --- | --- |
| How is a Private CA different from a self-signed server certificate? | The root CA is self-signed and the client deliberately trusts it; the CA signs a separate server certificate. A server is not trusted just because it has some certificate. |
| Does the CA encrypt the echo data? | The CA signs certificates for authentication. Data is protected with symmetric session keys; the CA takes no part in individual records. |
| Is the 2048-bit RSA server key used to exchange the secret? | In the ECDHE lab, RSA is used for authentication/signatures; ECDHE computes the ephemeral shared secret. There is no RSA key transport. |
| Are the key share and the public key in the certificate the same? | Different roles and different key pairs: the key share is ephemeral ECDHE; the certificate public key belongs to the authentication private key. |
| What does forward secrecy mean? | A later leak of the long-term authentication key does not by itself recover old session keys, if ECDHE was done correctly and the ephemeral keys were destroyed. A leaked session key log still decrypts that session. |
| Why does loopback still need the hostname localhost? | The TCP address says where to connect; SNI and the checked name say which certificate identity is expected. The SAN is `DNS:localhost`, not `IP:127.0.0.1`. |
| Why pin both minimum and maximum version? | So each test measures exactly the requested version and does not silently negotiate another one. |
| Why is one recv not necessarily one line? | TCP is a byte stream; data may arrive split across several recv calls or TLS records. Server and client accumulate until the newline. |
| Does a failing client stop the server? | The server catches errors per connection and returns to accept; it has a deadline and a line-length limit. It is still sequential, not tuned for many simultaneous clients. |
| Do TLS 1.3 cipher suite names mention RSA/ECDHE? | No. 1.3 suites describe the AEAD and hash; key exchange and signature algorithms are negotiated separately. |
| Why are 3 flights only 1 RTT? | The client sends CH, receives the server flight after one round trip, then sends Finished and data; it does not wait for another server reply before sending data. |
| Does NewSessionTicket add an RTT? | In TLS 1.3 it is a post-handshake message; the client can send data before the ticket. The lab uses no resumption or 0-RTT. |
| Is the packet count equal to the flight count? | No; one flight can span several records/packets. Drop the TCP handshake and pure ACKs, then group messages by direction and by waiting for a reply. |
| Why does the benchmark exclude the TCP connect? | The goal is to compare the TLS handshake alone; the timer sits right before/after do_handshake. Total connection setup would be a different quantity. |
| Why use the median next to the mean? | An outlier of 10.2762 ms in the TLS 1.2 data pulls the mean up; the median is less sensitive. One measurement run per version does not support general conclusions. |
| Why turn off SSLKEYLOGFILE during the benchmark? | To avoid the cost of writing secrets changing the measurement; captures were made in a separate session. |
| Expired/mismatch are still signed by the CA, so why does the client reject them? | The CA signature is only one condition; validity period and name must be right too. M5 confirms the specific codes 10/62, exit 4. |
| Does Wireshark decrypting mean TLS is broken? | The endpoint exported the session's secrets through the key log; Wireshark derives keys from them. It does not recover keys from the capture alone. |

### 4.2. Vĩnh — draft, Vĩnh to review

| Question | Short answer |
| --- | --- |
| Where in the code does the client verify the certificate? | `ssl.create_default_context(cafile=...)` enables `CERT_REQUIRED` and `check_hostname`; `server_hostname=localhost` is used for both SNI and name checking. Nothing turns the check off. |
| Why does mismatch fail even if the CN might be right? | Python/OpenSSL matches the name against the SAN; the mismatch certificate has only `DNS:wrong.local`. Error code 62 is hostname mismatch. |
| How does the client tell a certificate error from other errors? | It catches `ssl.SSLCertVerificationError` separately, prints `verify_code`/`verify_message`, `RESULT=CERT_VERIFY`, exit 4. TCP failure is exit 3, other TLS errors 5, wrong echo 6. The M5 tests do not count a TCP or version failure as a successful certificate failure. |
| Does the server know the client rejected it? | The client sends an alert, and the server usually logs a handshake error, but the exact text varies (`sslv3 alert certificate expired`, `bad certificate`, `EOF occurred in violation of protocol` or `WinError 10054`). Do not rely on one message. |
| Why not change the system clock to make an expired certificate? | The expired certificate is signed by the CA with an end date in the past; changing the clock would affect the CA and the other certificates, so the experiment would no longer change a single condition. |
| How do you capture loopback packets on Windows? | 127.0.0.1 packets do not go through the network card; Npcap provides the interface `Adapter for loopback traffic capture`. Start capturing before the client opens TCP. |
| How do you know the capture is TLS 1.3? | The `supported_versions` extension in ServerHello is 0x0304; `legacy_version` is always 0x0303 so it cannot be used to conclude. |
| What does ChangeCipherSpec do in TLS 1.3? | It is only a middlebox-compatibility record (RFC 8446 §D.4) and changes no keys. In TLS 1.2 it is the step that switches to the new keys. |
| Why can the certificate be read without a key log in TLS 1.2 but not in 1.3? | TLS 1.2 sends the Certificate before ChangeCipherSpec, in the clear; TLS 1.3 encrypts everything after ServerHello. |
| What does the key log contain? | TLS 1.3: the handshake and application traffic secrets by client random; TLS 1.2: the master secret by client random. Wireshark derives keys from them. |
| Can the server's private key decrypt the capture? | No, because the key exchange is ECDHE; the RSA private key is used only to sign. You need the session's secrets (the key log). |
| Does the key log defeat forward secrecy? | Forward secrecy protects against a leak of long-term keys. A key log holds the session's own secrets, so whoever has it can decrypt that session; a real key log must stay secret. Our repo deliberately includes only those of the "Hello TLS" lab sessions. |
| Which key encrypts NewSessionTicket? | The application traffic key, because it is a post-handshake message (RFC 8446 §4.6). |

References: [RFC 8446 §2, §4.4, §7.1](https://www.rfc-editor.org/rfc/rfc8446.html), [RFC 5246 §7.3](https://www.rfc-editor.org/rfc/rfc5246.html#section-7.3), [Python 3.12 ssl](https://docs.python.org/3.12/library/ssl.html). Both of you should study the whole [Learning Hub](../theory/TLS_Learning_Hub.html).

## 5. Fallbacks

| Situation | Action |
| --- | --- |
| Ports 8443–8445 in use | Check for old server terminals and stop exactly the team's own processes; restart. Do not kill processes you do not recognize. |
| `RESULT=TCP` | Check the server and port; this is not a certificate verification error. |
| TLS version mismatch | Use the same `--tls` on both server and client. |
| Cannot open the slide viewer | Open the PDF with any viewer; the script is in this document. |
| Live demo fails | Use the saved logs/CSV/captures and say clearly these are results from an earlier run; do not describe them as a live run that just succeeded. |
| No plaintext visible in Wireshark | Check that the capture and key log are the right pair, Decode As TLS, and Follow TLS Stream as in the M6 README. |
| Wireshark still decrypts at the "before key log" step | The old key log path is still in Preferences; clear it and reopen the capture. |
