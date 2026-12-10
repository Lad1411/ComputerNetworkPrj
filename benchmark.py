"""Measure verified full TLS handshakes, excluding TCP and context creation."""

import argparse
import csv
import os
from pathlib import Path
import socket
import ssl
import statistics
import time

VERSIONS = {"1.2": ssl.TLSVersion.TLSv1_2, "1.3": ssl.TLSVersion.TLSv1_3}
WARMUP_RUNS = 3


def measure(args) -> dict:
    context = ssl.create_default_context(cafile=args.ca)
    context.minimum_version = context.maximum_version = VERSIONS[args.tls]
    if args.tls == "1.2":
        context.set_ciphers("ECDHE+AESGCM")
    with socket.create_connection((args.host, args.port), timeout=5.0) as raw:
        with context.wrap_socket(raw, server_hostname=args.hostname,
                                 do_handshake_on_connect=False) as tls:
            start = time.perf_counter()
            tls.do_handshake()
            end = time.perf_counter()
            if tls.session_reused:
                raise ValueError("session unexpectedly reused")
            if tls.version() != f"TLSv{args.tls}":
                raise ValueError(f"unexpected TLS version: {tls.version()}")
            return {"tls_version": tls.version(), "cipher": tls.cipher()[0],
                    "session_reused": tls.session_reused, "handshake_ms": (end - start) * 1000}


def main() -> int:
    os.environ.pop("SSLKEYLOGFILE", None)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8443)
    parser.add_argument("--hostname", default="localhost")
    parser.add_argument("--ca", default="certs/ca.crt")
    parser.add_argument("--tls", choices=VERSIONS, default="1.3")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    try:
        for _ in range(WARMUP_RUNS):
            measure(args)
        rows = [{"run": run, **measure(args)} for run in range(1, args.runs + 1)]
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=[
                "run", "tls_version", "cipher", "session_reused", "handshake_ms"])
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, EOFError, ValueError) as exc:
        print(f"[benchmark] failed: {exc}", flush=True)
        return 1

    samples = [row["handshake_ms"] for row in rows]
    stdev = statistics.stdev(samples) if len(samples) > 1 else 0.0
    print(f"TLS {args.tls}: n={len(samples)}, mean={statistics.mean(samples):.6f} ms, "
          f"median={statistics.median(samples):.6f} ms, stdev={stdev:.6f} ms, "
          f"min={min(samples):.6f} ms, max={max(samples):.6f} ms "
          f"(warm-ups={WARMUP_RUNS}, keylog=off)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
