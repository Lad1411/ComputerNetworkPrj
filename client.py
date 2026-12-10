"""TLS echo client (module M4) for the Computer Networks TLS project.

Connects to the TLS echo server over TCP, performs a TLS handshake that
verifies the server certificate against a private CA and checks the
hostname, then sends one UTF-8 line and verifies the byte-for-byte echo.

The client never disables certificate or hostname verification: it always
uses ``CERT_REQUIRED`` with ``check_hostname`` enabled. When the environment
variable ``SSLKEYLOGFILE`` is set, per-session TLS secrets are written to
that file (for Wireshark decryption); when it is unset no secrets are ever
written.

Usage (PowerShell, from the repository root):

    # TLS 1.3 against the default target (127.0.0.1:8443, hostname localhost)
    .\\.venv\\Scripts\\python.exe client.py --tls 1.3 --message "Hello TLS"

    # TLS 1.2 with an explicit CA bundle
    .\\.venv\\Scripts\\python.exe client.py --tls 1.2 --ca .dev-certs/ca.crt

    # Capture a key log for Wireshark decryption
    $env:SSLKEYLOGFILE = "$PWD\\captures\\tls13_keys.log"
    .\\.venv\\Scripts\\python.exe client.py --tls 1.3

Exit codes: 0 OK, 2 USAGE, 3 TCP, 4 CERT_VERIFY, 5 TLS, 6 ECHO. A final
machine-readable ``RESULT=<KIND>`` line is always printed to stdout.
"""

import argparse
import os
import socket
import ssl
import sys

# Map the CLI label to the matching ssl.TLSVersion constant.
VERSIONS = {"1.2": ssl.TLSVersion.TLSv1_2, "1.3": ssl.TLSVersion.TLSv1_3}

# Exit codes for the machine-readable RESULT line.
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_TCP = 3
EXIT_CERT_VERIFY = 4
EXIT_TLS = 5
EXIT_ECHO = 6


def build_parser() -> argparse.ArgumentParser:
    """Return the argument parser with the section 3.2 client CLI."""
    parser = argparse.ArgumentParser(
        description="TLS echo client: verify the server cert, send one UTF-8 line, check the echo."
    )
    parser.add_argument("--host", default="127.0.0.1", help="TCP host to connect to (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8443, help="TCP port (default 8443)")
    parser.add_argument("--hostname", default="localhost", help="name for SNI and hostname verification")
    parser.add_argument("--ca", default="certs/ca.crt", help="CA certificate bundle used to verify the server")
    parser.add_argument("--tls", choices=sorted(VERSIONS), default="1.3", help="TLS version to pin (default 1.3)")
    parser.add_argument("--message", default="Hello TLS", help="line of text to send (default 'Hello TLS')")
    parser.add_argument("--timeout", type=float, default=5.0, help="socket timeout in seconds (default 5.0)")
    return parser


def format_subject(cert: dict) -> str:
    """Render the peer certificate subject as 'CN=..., O=...' style text."""
    parts = []
    for rdn in cert.get("subject", ()):
        for key, value in rdn:
            parts.append(f"{key}={value}")
    return ", ".join(parts) or "<none>"


def format_san(cert: dict) -> str:
    """Render the peer certificate subjectAltName entries."""
    entries = cert.get("subjectAltName", ())
    return ", ".join(f"{kind}:{value}" for kind, value in entries) or "<none>"


def fail(kind: str, code: int, message: str, stdout_extra: str | None = None) -> int:
    """Report an error on stderr, print RESULT=<kind>, and return the exit code.

    ``stdout_extra`` is printed to stdout before the RESULT line (used for the
    verify_code / verify_message details on a certificate verification error).
    """
    print(f"[client] error: {message}", file=sys.stderr)
    if stdout_extra is not None:
        print(stdout_extra)
    print(f"RESULT={kind}")
    sys.stdout.flush()
    return code


def main(argv: list[str] | None = None) -> int:
    """Run the client and return a process exit code (never raises)."""
    args = build_parser().parse_args(argv)
    target = f"{args.host}:{args.port} (hostname={args.hostname}, tls={args.tls}, ca={args.ca})"
    print(f"[client] target: {target}", flush=True)

    # Step 1: verify the CA file up front so a missing/unreadable bundle is a
    # USAGE error, not a connection attempt.
    try:
        with open(args.ca, "rb") as handle:
            handle.read(1)
    except OSError as exc:
        return fail("USAGE", EXIT_USAGE, f"CA file missing or unreadable: {args.ca} ({exc})")

    # Step 2: build a verifying context. create_default_context already sets
    # CERT_REQUIRED + check_hostname, but we set them explicitly so the intent
    # is obvious and cannot be lost.
    try:
        ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=args.ca)
    except (ssl.SSLError, OSError) as exc:
        return fail("USAGE", EXIT_USAGE, f"cannot load CA file {args.ca}: {exc}")
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.check_hostname = True
    # Pin both ends so the negotiated version is exactly the requested one.
    ctx.minimum_version = ctx.maximum_version = VERSIONS[args.tls]
    if args.tls == "1.2":
        # Restrict TLS 1.2 to ECDHE + AEAD suites as agreed in section 3.2.
        ctx.set_ciphers("ECDHE+AESGCM")

    # Step 3: honour SSLKEYLOGFILE for Wireshark decryption, only when set.
    keylog_path = os.environ.get("SSLKEYLOGFILE")
    if keylog_path and not ctx.keylog_filename:
        ctx.keylog_filename = keylog_path
    if ctx.keylog_filename:
        print(f"[client] key log: {ctx.keylog_filename}", flush=True)

    # Step 4: open the TCP connection. Everything here is pre-TLS -> TCP errors.
    sock = None
    tls = None
    try:
        try:
            sock = socket.create_connection((args.host, args.port), args.timeout)
            sock.settimeout(args.timeout)
        except ConnectionRefusedError as exc:
            return fail("TCP", EXIT_TCP, f"connection refused: {exc}")
        except (socket.timeout, TimeoutError) as exc:
            return fail("TCP", EXIT_TCP, f"connect timed out: {exc}")
        except OSError as exc:
            return fail("TCP", EXIT_TCP, f"TCP connection failed: {exc}")

        # Step 5: TLS handshake. SSLCertVerificationError is a subclass of
        # SSLError, so it must be caught first.
        try:
            tls = ctx.wrap_socket(sock, server_hostname=args.hostname)
        except ssl.SSLCertVerificationError as exc:
            extra = f"[client] verify_code={exc.verify_code} verify_message={exc.verify_message}"
            return fail("CERT_VERIFY", EXIT_CERT_VERIFY, f"certificate verification failed: {exc}", extra)
        except ssl.SSLError as exc:
            return fail("TLS", EXIT_TLS, f"TLS handshake failed: {exc}")
        except (socket.timeout, TimeoutError) as exc:
            return fail("TLS", EXIT_TLS, f"TLS handshake timed out: {exc}")
        except OSError as exc:
            return fail("TLS", EXIT_TLS, f"TLS handshake socket error: {exc}")

        # Log the negotiated parameters and the verified peer identity.
        cipher = tls.cipher()
        cipher_name = cipher[0] if cipher else "<none>"
        cert = tls.getpeercert() or {}
        print(f"[client] tls.version(): {tls.version()}", flush=True)
        print(f"[client] tls.cipher(): {cipher_name}", flush=True)
        print(f"[client] peer subject: {format_subject(cert)}", flush=True)
        print(f"[client] peer SAN: {format_san(cert)}", flush=True)

        # Step 6: send exactly one newline-terminated line.
        sent = args.message.encode("utf-8")
        if not sent.endswith(b"\n"):
            sent += b"\n"
        print(f"[client] sent: {sent!r}", flush=True)

        # Step 7: read until the buffer ends with a newline or hits EOF. A
        # single recv() is never assumed to be enough.
        try:
            tls.sendall(sent)
            received = b""
            while not received.endswith(b"\n"):
                chunk = tls.recv(4096)
                if not chunk:
                    return fail("ECHO", EXIT_ECHO, f"EOF before newline; received {received!r}")
                received += chunk
        except (socket.timeout, TimeoutError) as exc:
            return fail("ECHO", EXIT_ECHO, f"timeout waiting for echo: {exc}")
        except ssl.SSLError as exc:
            return fail("ECHO", EXIT_ECHO, f"TLS error during echo: {exc}")
        except OSError as exc:
            return fail("ECHO", EXIT_ECHO, f"socket error during echo: {exc}")

        print(f"[client] received: {received!r}", flush=True)

        # Step 8: the echo must match the sent bytes exactly.
        if received != sent:
            return fail("ECHO", EXIT_ECHO, f"echo mismatch: sent {sent!r} but received {received!r}")

        print("RESULT=OK")
        sys.stdout.flush()
        return EXIT_OK
    finally:
        # Close the TLS socket (which also closes the underlying TCP socket),
        # or the raw socket if the handshake never completed.
        for resource in (tls, sock):
            if resource is not None:
                try:
                    resource.close()
                except OSError:
                    pass


if __name__ == "__main__":
    sys.exit(main())
