"""Certificate verification tests for module M5 (requirement R5).

These tests drive the real ``client.py`` (module M4) against a freshly started
echo server for each certificate mode. The server is started as a subprocess,
the client is run as a subprocess, and every result is written to an evidence
log under ``evidence/certificates/``.

Cases
-----
TC01  valid     -> handshake + echo succeed, exit code 0, RESULT=OK
TC02  expired   -> exit code 4, RESULT=CERT_VERIFY, verify_code 10
TC03  mismatch  -> exit code 4, RESULT=CERT_VERIFY, verify_code 62
TC04  valid     -> baseline still works after the two failures, exit code 0

A TCP/TLS/echo failure (exit 3, 5 or 6) is explicitly *not* accepted as a
certificate failure: TC02 and TC03 assert the exact exit code 4.

Run from the repository root::

    py -m unittest -v tests.test_certificates
    py tests/test_certificates.py

Configuration (all optional, read from the environment)
-------------------------------------------------------
``TLS_TEST_SERVER``
    Path to the echo server script implementing the section 3.2 server CLI
    (``--host --port --tls --cert {valid,expired,mismatch}``).
    Default: ``server.py``.
``TLS_TEST_CA``
    Path to the CA bundle the client verifies against.
    Default: ``certs/ca.crt``.
``TLS_TEST_PORT``
    TCP port used for the per-case server. Default: ``8543`` (a test port, so
    it does not collide with the 8443 demo server).
``TLS_TEST_TLS``
    TLS version pinned for every case (same value for all three certificate
    modes, per the assignment). Default: ``1.3``.
``TLS_TEST_EVIDENCE_DIR``
    Directory (relative to the repo root) for the evidence logs. Default:
    ``evidence/certificates``. Point it at ``.test-logs/certificates`` for a
    trial run that must not overwrite the official evidence.

Until the official M1/M2 files are merged, point the two path variables at the
development fixture::

    $env:TLS_TEST_SERVER = ".dev-certs/dev_server.py"
    $env:TLS_TEST_CA = ".dev-certs/ca.crt"
    py -m unittest -v tests.test_certificates

If the server script or the CA file does not exist, the whole module is
skipped with a clear message (``setUpModule``).
"""

import os
import re
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

# Repository root, independent of the current working directory.
REPO_ROOT = Path(__file__).resolve().parents[1]

# Configuration with the documented defaults.
SERVER_SCRIPT = os.environ.get("TLS_TEST_SERVER", "server.py")
CA_FILE = os.environ.get("TLS_TEST_CA", "certs/ca.crt")
PORT = int(os.environ.get("TLS_TEST_PORT", "8543"))
TLS_VERSION = os.environ.get("TLS_TEST_TLS", "1.3")

HOST = "127.0.0.1"
HOSTNAME = "localhost"
MESSAGE = "Hello TLS"

EVIDENCE_DIR = REPO_ROOT / os.environ.get("TLS_TEST_EVIDENCE_DIR", "evidence/certificates")

# Timing limits (seconds).
PORT_WAIT_TIMEOUT = 10.0
CLIENT_RUN_TIMEOUT = 30.0
SERVER_STOP_TIMEOUT = 5.0

# OpenSSL verify codes asserted by the spec.
X509_V_ERR_CERT_HAS_EXPIRED = 10
X509_V_ERR_HOSTNAME_MISMATCH = 62

# Client prints: "[client] verify_code=10 verify_message=..."
VERIFY_RE = re.compile(r"verify_code=(\d+)\s+verify_message=(.*)")


def resolve(path_str):
    """Resolve a possibly relative configured path against the repo root."""
    path = Path(path_str)
    return path if path.is_absolute() else REPO_ROOT / path


def iso_now():
    """Return an ISO-8601 timestamp using only the standard library."""
    return time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime())


def setUpModule():
    """Skip the entire module if the configured server or CA is absent."""
    server_path = resolve(SERVER_SCRIPT)
    ca_path = resolve(CA_FILE)
    if not server_path.is_file():
        raise unittest.SkipTest(
            "TLS test server script not found: "
            f"{server_path}\n"
            "Set TLS_TEST_SERVER (e.g. .dev-certs/dev_server.py) or merge the "
            "official server.py."
        )
    if not ca_path.is_file():
        raise unittest.SkipTest(
            "TLS test CA file not found: "
            f"{ca_path}\n"
            "Set TLS_TEST_CA (e.g. .dev-certs/ca.crt) or run "
            "scripts/generate_certs.sh to create certs/ca.crt."
        )


def _as_text(value):
    """Normalise subprocess output (str, bytes or None) to text."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def wait_for_port(proc, port, timeout=PORT_WAIT_TIMEOUT):
    """Poll a plain TCP connect until the server accepts connections.

    Returns True once a connect succeeds, or False if the server process exits
    or the timeout elapses. A plain TCP probe is enough: it only proves the
    listening socket is open, it does not perform (or judge) a TLS handshake.
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return False
        try:
            with socket.create_connection((HOST, port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.05)
    return False


def stop_server(proc):
    """Terminate the server process, with a kill fallback."""
    if proc is None:
        return
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=SERVER_STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=SERVER_STOP_TIMEOUT)
            except subprocess.TimeoutExpired:
                pass


def parse_verify(text):
    """Extract (verify_code, verify_message) from the client output.

    Returns (None, "") when the client did not print a verification line.
    """
    match = VERIFY_RE.search(text)
    if not match:
        return None, ""
    return int(match.group(1)), match.group(2).strip()


def write_evidence(path, tc, mode, server_cmd, client_cmd, returncode,
                   client_stdout, client_stderr, server_output, note=None):
    """Overwrite the evidence log for one case with the full record."""
    lines = [
        "# certificate test evidence",
        f"test: {tc}",
        f"mode: {mode}",
        f"timestamp: {iso_now()}",
        f"server command: {subprocess.list2cmdline(server_cmd)}",
        f"client command: {subprocess.list2cmdline(client_cmd)}",
    ]
    if returncode is None:
        lines.append("return code: <client did not run to completion>")
    else:
        lines.append(f"return code: {returncode}")
    if note:
        lines.append(f"note: {note}")
    lines.extend([
        "",
        "----- client stdout -----",
        client_stdout.rstrip("\n"),
        "----- client stderr -----",
        client_stderr.rstrip("\n"),
        "----- server output -----",
        server_output.rstrip("\n"),
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def run_case(test_case, tc, mode):
    """Start a server for *mode*, run the client once, and record evidence.

    Returns a dict with ``returncode``, ``stdout``, ``stderr`` and
    ``evidence`` (path). Raises a test failure if the server never opened the
    port or the client did not finish, so those conditions are never mistaken
    for a certificate result.
    """
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence_path = EVIDENCE_DIR / f"{tc}_{mode}.log"
    server_log = EVIDENCE_DIR / f".{tc}_{mode}.server.tmp"

    server_cmd = [
        sys.executable, SERVER_SCRIPT,
        "--host", HOST,
        "--port", str(PORT),
        "--tls", TLS_VERSION,
        "--cert", mode,
    ]
    client_cmd = [
        sys.executable, "client.py",
        "--host", HOST,
        "--port", str(PORT),
        "--hostname", HOSTNAME,
        "--ca", CA_FILE,
        "--tls", TLS_VERSION,
        "--message", MESSAGE,
    ]

    client_stdout = ""
    client_stderr = ""
    returncode = None
    note = None
    port_open = False
    timed_out = False

    # Capture the server stdout/stderr into a file (section 2 of the brief).
    with open(server_log, "w", encoding="utf-8", newline="\n") as log_handle:
        server_proc = subprocess.Popen(
            server_cmd,
            cwd=str(REPO_ROOT),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            port_open = wait_for_port(server_proc, PORT)
            if port_open:
                try:
                    completed = subprocess.run(
                        client_cmd,
                        cwd=str(REPO_ROOT),
                        capture_output=True,
                        text=True,
                        timeout=CLIENT_RUN_TIMEOUT,
                    )
                    returncode = completed.returncode
                    client_stdout = _as_text(completed.stdout)
                    client_stderr = _as_text(completed.stderr)
                except subprocess.TimeoutExpired as exc:
                    timed_out = True
                    client_stdout = _as_text(exc.stdout)
                    client_stderr = _as_text(exc.stderr)
            else:
                note = f"server did not open port {PORT} within {PORT_WAIT_TIMEOUT:.0f}s"
        finally:
            stop_server(server_proc)

    server_output = ""
    if server_log.exists():
        server_output = server_log.read_text(encoding="utf-8", errors="replace")
        try:
            server_log.unlink()
        except OSError:
            pass

    write_evidence(
        evidence_path, tc, mode, server_cmd, client_cmd, returncode,
        client_stdout, client_stderr, server_output, note,
    )

    # A port that never opened or a hung client is a test failure, not a
    # certificate result: fail loudly and point at the evidence log.
    if not port_open:
        test_case.fail(
            f"{tc}: server did not open port {HOST}:{PORT} within "
            f"{PORT_WAIT_TIMEOUT:.0f}s (see {evidence_path})"
        )
    if timed_out:
        test_case.fail(
            f"{tc}: client did not finish within {CLIENT_RUN_TIMEOUT:.0f}s "
            f"(see {evidence_path})"
        )

    return {
        "returncode": returncode,
        "stdout": client_stdout,
        "stderr": client_stderr,
        "evidence": evidence_path,
    }


class CertificateTests(unittest.TestCase):
    """TC01-TC04 per section 5 (M5) of the work assignment."""

    def test_tc01_valid(self):
        result = run_case(self, "TC01", "valid")
        self.assertEqual(
            result["returncode"], 0,
            msg=f"TC01: expected exit 0, got {result['returncode']} (see {result['evidence']})",
        )
        self.assertIn("RESULT=OK", result["stdout"])
        # The client echoes the exact bytes it sent, including the newline.
        self.assertIn("received: b'Hello TLS\\n'", result["stdout"])

    def test_tc02_expired(self):
        result = run_case(self, "TC02", "expired")
        self.assertEqual(
            result["returncode"], 4,
            msg=(
                f"TC02: expected certificate error exit 4, got "
                f"{result['returncode']}; 3/5/6 are TCP/TLS/echo failures, not "
                f"certificate errors (see {result['evidence']})"
            ),
        )
        self.assertIn("RESULT=CERT_VERIFY", result["stdout"])
        code, message = parse_verify(result["stdout"])
        self.assertEqual(
            code, X509_V_ERR_CERT_HAS_EXPIRED,
            msg=f"TC02: expected verify_code 10, got {code} (see {result['evidence']})",
        )
        self.assertIn("expired", message.lower())

    def test_tc03_mismatch(self):
        result = run_case(self, "TC03", "mismatch")
        self.assertEqual(
            result["returncode"], 4,
            msg=(
                f"TC03: expected certificate error exit 4, got "
                f"{result['returncode']}; 3/5/6 are TCP/TLS/echo failures, not "
                f"certificate errors (see {result['evidence']})"
            ),
        )
        self.assertIn("RESULT=CERT_VERIFY", result["stdout"])
        code, message = parse_verify(result["stdout"])
        self.assertEqual(
            code, X509_V_ERR_HOSTNAME_MISMATCH,
            msg=f"TC03: expected verify_code 62, got {code} (see {result['evidence']})",
        )
        self.assertIn("mismatch", message.lower())

    def test_tc04_valid_after_failures(self):
        result = run_case(self, "TC04", "valid")
        self.assertEqual(
            result["returncode"], 0,
            msg=f"TC04: expected exit 0, got {result['returncode']} (see {result['evidence']})",
        )
        self.assertIn("RESULT=OK", result["stdout"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
