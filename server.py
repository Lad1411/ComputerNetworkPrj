"""Sequential TLS echo server for one newline-terminated message per connection."""

import argparse
import socket
import ssl
import time

VERSIONS = {"1.2": ssl.TLSVersion.TLSv1_2, "1.3": ssl.TLSVersion.TLSv1_3}
CERTIFICATES = {"valid": "server.crt", "expired": "expired.crt", "mismatch": "mismatched.crt"}
MAX_LINE_LENGTH = 64 * 1024


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--tls", choices=VERSIONS, default="1.3")
    parser.add_argument("--cert", choices=CERTIFICATES, default="valid")
    args = parser.parse_args()

    try:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = context.maximum_version = VERSIONS[args.tls]
        if args.tls == "1.2":
            context.set_ciphers("ECDHE+AESGCM")
        context.load_cert_chain(f"certs/{CERTIFICATES[args.cert]}", "certs/server.key")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind((args.host, args.port))
            listener.listen()
            listener.settimeout(1.0)
            print(f"[server] listening on {args.host}:{args.port}, TLS {args.tls}, cert={args.cert}", flush=True)
            while True:
                try:
                    raw, address = listener.accept()
                except TimeoutError:
                    continue
                with raw:
                    print(f"[server] connection: {address}", flush=True)
                    stage = "handshake"
                    try:
                        raw.settimeout(5.0)
                        with context.wrap_socket(raw, server_side=True) as tls:
                            deadline = time.monotonic() + 5.0
                            print(f"[server] negotiated: {tls.version()}, cipher={tls.cipher()[0]}", flush=True)
                            stage = "echo"
                            data = bytearray()
                            while b"\n" not in data:
                                remaining = deadline - time.monotonic()
                                if remaining <= 0:
                                    raise TimeoutError("line read deadline exceeded")
                                tls.settimeout(remaining)
                                chunk = tls.recv(4096)
                                if not chunk:
                                    print(f"[server] EOF before newline ({len(data)} bytes)", flush=True)
                                    break
                                data.extend(chunk)
                                if len(data) > MAX_LINE_LENGTH and b"\n" not in data[:MAX_LINE_LENGTH]:
                                    print(f"[server] line exceeds {MAX_LINE_LENGTH} bytes", flush=True)
                                    break
                            else:
                                line = bytes(data[:data.index(b"\n") + 1])
                                tls.settimeout(5.0)
                                tls.sendall(line)
                                print(f"[server] echo: {line!r}", flush=True)
                                stage = "shutdown"
                                tls.unwrap()
                    except (OSError, EOFError) as exc:
                        print(f"[server] {stage} error: {exc}", flush=True)
    except KeyboardInterrupt:
        print("[server] stopped", flush=True)
        return 0
    except OSError as exc:
        print(f"[server] error: {exc}", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
