"""TCP relay that delays every byte by a fixed time per direction, to add an RTT on loopback."""

import argparse
import queue
import socket
import threading
import time


def pump(source: socket.socket, sink: socket.socket, delay: float) -> None:
    pending = queue.Queue()

    def deliver() -> None:
        while True:
            due, data = pending.get()
            time.sleep(max(0.0, due - time.perf_counter()))
            try:
                if not data:
                    sink.shutdown(socket.SHUT_WR)
                    return
                sink.sendall(data)
            except OSError:
                return

    sender = threading.Thread(target=deliver, daemon=True)
    sender.start()
    data = b"start"
    while data:
        try:
            data = source.recv(65536)
        except OSError:
            data = b""
        pending.put((time.perf_counter() + delay, data))
    sender.join()


def relay(client: socket.socket, target: tuple[str, int], delay: float) -> None:
    try:
        with client, socket.create_connection(target, timeout=5.0) as server:
            server.settimeout(None)
            for sock in (client, server):
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            back = threading.Thread(target=pump, args=(server, client, delay), daemon=True)
            back.start()
            pump(client, server, delay)
            back.join()
    except OSError as exc:
        print(f"[relay] error: {exc}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=9443)
    parser.add_argument("--target-port", type=int, default=8443)
    parser.add_argument("--delay-ms", type=float, default=25.0, help="delay per direction (RTT = twice this)")
    args = parser.parse_args()
    with socket.create_server(("127.0.0.1", args.port)) as listener:
        listener.settimeout(1.0)
        print(f"[relay] 127.0.0.1:{args.port} -> {args.target_port}, added RTT {2 * args.delay_ms:g} ms", flush=True)
        try:
            while True:
                try:
                    client, _ = listener.accept()
                except TimeoutError:
                    continue
                client.settimeout(None)
                threading.Thread(target=relay, args=(client, ("127.0.0.1", args.target_port), args.delay_ms / 1000),
                                 daemon=True).start()
        except KeyboardInterrupt:
            print("[relay] stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
