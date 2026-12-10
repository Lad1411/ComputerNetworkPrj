"""Acceptance tests for Đức's modules: M1 (certificates), M2 (server.py),
M3 (benchmark.py). Standard library only.

Prerequisite (Git Bash, repo root)::

    bash scripts/generate_certs.sh

Run::

    py -m unittest -v tests.test_server

Uses TCP port ``TLS_SERVER_TEST_PORT`` (default 8743) so it never collides
with the 8443 demo server or the 8543 port of tests.test_certificates.
"""

import csv
import os
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CERTS = REPO_ROOT / "certs"
CA = CERTS / "ca.crt"
PORT = int(os.environ.get("TLS_SERVER_TEST_PORT", "8743"))
HOST = "127.0.0.1"
HOSTNAME = "localhost"
OPENSSL = shutil.which("openssl")
# Benchmark must never inherit a key log from the caller's shell.
ENV = {k: v for k, v in os.environ.items() if k != "SSLKEYLOGFILE"}


def setUpModule():
    missing = [p.name for p in (CA, CERTS / "server.key", CERTS / "server.crt",
                                CERTS / "expired.crt", CERTS / "mismatched.crt")
               if not p.is_file()]
    if missing:
        raise unittest.SkipTest(f"run scripts/generate_certs.sh first (missing {missing})")


def openssl(*args):
    return subprocess.run([OPENSSL, *args], cwd=REPO_ROOT, capture_output=True, text=True)


def client_context(version):
    ctx = ssl.create_default_context(cafile=str(CA))
    ctx.minimum_version = ctx.maximum_version = version
    return ctx


class ServerMixin:
    """Starts ``server.py`` on PORT for one test and stops it afterwards."""

    def start_server(self, tls, cert="valid"):
        log_dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, log_dir, True)
        self.server_log = log_dir / "server.log"
        log = open(self.server_log, "w", encoding="utf-8")
        self.addCleanup(log.close)
        proc = subprocess.Popen(
            [sys.executable, "server.py", "--host", HOST, "--port", str(PORT),
             "--tls", tls, "--cert", cert],
            cwd=REPO_ROOT, stdout=log, stderr=subprocess.STDOUT, env=ENV)
        self.addCleanup(self._stop, proc)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                self.fail(f"server exited early:\n{self.server_log.read_text(errors='replace')}")
            try:
                socket.create_connection((HOST, PORT), timeout=0.5).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            self.fail("server did not open the port in 10 s")
        self.proc = proc
        return proc

    @staticmethod
    def _stop(proc):
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)

    def tls_connect(self, version):
        raw = socket.create_connection((HOST, PORT), timeout=5)
        return client_context(version).wrap_socket(raw, server_hostname=HOSTNAME)

    def echo(self, version, chunks):
        """Send *chunks* (bytes) separately, return (echo, tls_version, cipher)."""
        with self.tls_connect(version) as s:
            for c in chunks:
                s.sendall(c)
                time.sleep(0.05)  # force separate TLS records
            data = b""
            while not data.endswith(b"\n"):
                part = s.recv(4096)
                if not part:
                    break
                data += part
            return data, s.version(), s.cipher()[0]


@unittest.skipUnless(OPENSSL, "openssl not on PATH")
class TestM1Certificates(unittest.TestCase):

    def verify(self, cert):
        return openssl("verify", "-CAfile", "certs/ca.crt", "-purpose", "sslserver",
                       "-verify_hostname", HOSTNAME, f"certs/{cert}")

    def test_valid_verifies(self):
        r = self.verify("server.crt")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_expired_fails_only_on_date(self):
        r = self.verify("expired.crt")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("expired", (r.stdout + r.stderr).lower())
        self.assertNotIn("hostname mismatch", (r.stdout + r.stderr).lower())

    def test_mismatch_fails_only_on_hostname(self):
        r = self.verify("mismatched.crt")
        self.assertNotEqual(r.returncode, 0)
        out = (r.stdout + r.stderr).lower()
        self.assertIn("hostname mismatch", out)
        self.assertNotIn("expired", out)
        # Same chain, same dates rules: verifying without the hostname passes.
        r = openssl("verify", "-CAfile", "certs/ca.crt", "-purpose", "sslserver",
                    "certs/mismatched.crt")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_extensions(self):
        for cert, san in (("server.crt", "DNS:localhost"), ("expired.crt", "DNS:localhost"),
                          ("mismatched.crt", "DNS:wrong.local")):
            with self.subTest(cert=cert):
                text = openssl("x509", "-in", f"certs/{cert}", "-noout", "-text").stdout
                self.assertIn(san, text)
                self.assertIn("CA:FALSE", text)
                self.assertIn("TLS Web Server Authentication", text)
                if cert == "mismatched.crt":
                    self.assertNotIn("localhost", text.split("Subject Alternative Name")[1])
        ca = openssl("x509", "-in", "certs/ca.crt", "-noout", "-text").stdout
        self.assertIn("CA:TRUE", ca)
        self.assertIn("Certificate Sign", ca)

    def test_ca_valid_on_defense_day(self):
        # 23/12/2026 defense; CA must outlive it (checkend is relative to now).
        days = (time.mktime((2027, 1, 1, 0, 0, 0, 0, 0, -1)) - time.time())
        r = openssl("x509", "-in", "certs/ca.crt", "-noout", "-checkend", str(int(max(days, 0))))
        self.assertEqual(r.returncode, 0, "CA expires before 2027-01-01")

    def test_all_certs_share_server_key(self):
        key_pub = openssl("pkey", "-in", "certs/server.key", "-pubout").stdout
        self.assertTrue(key_pub)
        for cert in ("server.crt", "expired.crt", "mismatched.crt"):
            with self.subTest(cert=cert):
                self.assertEqual(openssl("x509", "-in", f"certs/{cert}", "-noout", "-pubkey").stdout,
                                 key_pub)


class TestM2Server(ServerMixin, unittest.TestCase):

    def test_tls13_echo(self):
        self.start_server("1.3")
        data, version, _ = self.echo(ssl.TLSVersion.TLSv1_3, [b"Hello TLS\n"])
        self.assertEqual(data, b"Hello TLS\n")
        self.assertEqual(version, "TLSv1.3")

    def test_tls12_echo_ecdhe_aead(self):
        self.start_server("1.2")
        data, version, cipher = self.echo(ssl.TLSVersion.TLSv1_2, [b"Hello TLS\n"])
        self.assertEqual(data, b"Hello TLS\n")
        self.assertEqual(version, "TLSv1.2")
        self.assertIn("ECDHE", cipher)
        self.assertIn("GCM", cipher)

    def test_line_split_across_records_and_utf8(self):
        self.start_server("1.3")
        msg = "Xin chào TLS ✓\n".encode("utf-8")
        data, _, _ = self.echo(ssl.TLSVersion.TLSv1_3, [msg[:4], msg[4:9], msg[9:]])
        self.assertEqual(data, msg)

    def test_version_pinned(self):
        self.start_server("1.3")
        with self.assertRaises(ssl.SSLError):
            self.tls_connect(ssl.TLSVersion.TLSv1_2).close()
        self.assertIsNone(self.proc.poll(), "server died after a version mismatch")

    def test_survives_bad_clients(self):
        self.start_server("1.3")
        # 1. plain TCP garbage instead of a ClientHello
        with socket.create_connection((HOST, PORT), timeout=5) as s:
            s.sendall(b"GET / HTTP/1.0\r\n\r\n")
            try:
                s.recv(100)
            except OSError:
                pass
        # 2. client that rejects the server cert (wrong CA trust: default store)
        bad = ssl.create_default_context()
        with self.assertRaises(ssl.SSLError):
            with socket.create_connection((HOST, PORT), timeout=5) as raw:
                bad.wrap_socket(raw, server_hostname=HOSTNAME)
        # 3. handshake then close without sending a line
        self.tls_connect(ssl.TLSVersion.TLSv1_3).close()
        # 4. partial line then close
        s = self.tls_connect(ssl.TLSVersion.TLSv1_3)
        s.sendall(b"no newline")
        s.close()
        # server still serves a normal client afterwards
        data, _, _ = self.echo(ssl.TLSVersion.TLSv1_3, [b"still alive\n"])
        self.assertEqual(data, b"still alive\n")
        self.assertIsNone(self.proc.poll())

    def test_slow_client_is_dropped(self):
        # A client dribbling bytes without a newline must not hold the
        # sequential server forever (absolute per-line deadline, not per recv).
        self.start_server("1.3")
        s = self.tls_connect(ssl.TLSVersion.TLSv1_3)
        dropped = False
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                s.sendall(b"x")
            except OSError:
                dropped = True
                break
            time.sleep(0.25)
        s.close()
        self.assertTrue(dropped, "server kept a slow client open for 15 s")
        data, _, _ = self.echo(ssl.TLSVersion.TLSv1_3, [b"after slow\n"])
        self.assertEqual(data, b"after slow\n")

    def test_oversized_line_is_rejected(self):
        self.start_server("1.3")
        s = self.tls_connect(ssl.TLSVersion.TLSv1_3)
        dropped = False
        try:
            for _ in range(64):  # 2 MiB, no newline
                s.sendall(b"a" * 32768)
        except OSError:
            dropped = True
        if not dropped:
            s.settimeout(3)
            try:
                dropped = s.recv(1) == b""
            except TimeoutError:
                dropped = False  # server still waiting: buffer is unbounded
            except OSError:
                dropped = True
        s.close()
        self.assertTrue(dropped, "server accepted a 2 MiB line without newline")
        data, _, _ = self.echo(ssl.TLSVersion.TLSv1_3, [b"after big\n"])
        self.assertEqual(data, b"after big\n")
        self.assertIsNone(self.proc.poll())

    def test_cert_modes_load(self):
        for mode in ("expired", "mismatch"):
            with self.subTest(mode=mode):
                proc = self.start_server("1.3", cert=mode)
                with self.assertRaises(ssl.SSLCertVerificationError):
                    self.tls_connect(ssl.TLSVersion.TLSv1_3).close()
                self._stop(proc)

    def test_logs_version_and_cipher(self):
        self.start_server("1.2")
        self.echo(ssl.TLSVersion.TLSv1_2, [b"log me\n"])
        time.sleep(0.3)
        log = self.server_log.read_text(encoding="utf-8", errors="replace")
        self.assertIn("TLSv1.2", log)
        self.assertIn("ECDHE", log)


class TestM3Benchmark(ServerMixin, unittest.TestCase):

    def run_benchmark(self, tls, runs, output, port=PORT):
        return subprocess.run(
            [sys.executable, "benchmark.py", "--host", HOST, "--port", str(port),
             "--hostname", HOSTNAME, "--ca", "certs/ca.crt", "--tls", tls,
             "--runs", str(runs), "--output", str(output)],
            cwd=REPO_ROOT, capture_output=True, text=True, env=ENV, timeout=120)

    def tmp_csv(self, name):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        return d / name

    def test_csv_per_version(self):
        for tls, version in (("1.2", "TLSv1.2"), ("1.3", "TLSv1.3")):
            with self.subTest(tls=tls):
                proc = self.start_server(tls)
                out = self.tmp_csv(f"tls{tls}.csv")
                r = self.run_benchmark(tls, 5, out)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                with open(out, newline="", encoding="utf-8") as f:
                    reader = csv.DictReader(f)
                    for col in ("run", "tls_version", "cipher", "session_reused", "handshake_ms"):
                        self.assertIn(col, reader.fieldnames)
                    rows = list(reader)
                self.assertEqual(len(rows), 5)
                self.assertEqual([int(r["run"]) for r in rows], [1, 2, 3, 4, 5])
                for row in rows:
                    self.assertEqual(row["tls_version"], version)
                    self.assertEqual(row["session_reused"], "False")
                    self.assertGreater(float(row["handshake_ms"]), 0)
                    if tls == "1.2":
                        self.assertIn("ECDHE", row["cipher"])
                self.assertIn("mean", r.stdout.lower())
                self.assertIn("median", r.stdout.lower())
                self._stop(proc)

    def test_does_not_touch_other_output(self):
        self.start_server("1.3")
        other = self.tmp_csv("handshake_tls12.csv")
        other.write_text("sentinel\n", encoding="utf-8")
        r = self.run_benchmark("1.3", 2, other.with_name("handshake_tls13.csv"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(other.read_text(encoding="utf-8"), "sentinel\n")

    def test_fails_on_cert_error(self):
        self.start_server("1.3", cert="expired")
        out = self.tmp_csv("bad.csv")
        r = self.run_benchmark("1.3", 3, out)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("certificate", (r.stdout + r.stderr).lower())
        if out.exists():  # failures must never be written as samples
            with open(out, newline="", encoding="utf-8") as f:
                self.assertEqual(list(csv.DictReader(f)), [])

    def test_ignores_inherited_keylog(self):
        self.start_server("1.3")
        keylog = self.tmp_csv("keys.log")
        r = subprocess.run(
            [sys.executable, "benchmark.py", "--port", str(PORT), "--tls", "1.3",
             "--runs", "2", "--output", str(keylog.with_name("k.csv"))],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
            env={**ENV, "SSLKEYLOGFILE": str(keylog)})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(keylog.exists() and keylog.stat().st_size, "benchmark wrote TLS secrets")

    def test_fails_when_server_down(self):
        r = self.run_benchmark("1.3", 2, self.tmp_csv("down.csv"), port=PORT + 1)
        self.assertNotEqual(r.returncode, 0)

    def test_version_mismatch_fails(self):
        self.start_server("1.2")
        r = self.run_benchmark("1.3", 2, self.tmp_csv("mm.csv"))
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
