"""Container entrypoint: one worker, $PORT, genuinely dual-stack.

`uvicorn --host ::` alone is NOT dual-stack: Python/asyncio sets
IPV6_V6ONLY, so the socket answers [::1] and refuses 127.0.0.1 (measured
locally 2026-12-12). Railway private networking may resolve IPv6 first,
while Docker Compose service DNS and healthchecks are normally IPv4, so
either family alone breaks one of the two. Clearing IPV6_V6ONLY on a ::
socket serves both; if IPv6 is unavailable at all, fall back to IPv4.
"""
import os
import socket
import sys

import uvicorn


def _socket(port: int) -> socket.socket:
    try:
        sock = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        sock.bind(("::", port))
    except OSError:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", port))
    sock.listen(2048)
    return sock


def main() -> None:
    raw = os.environ.get("PORT", "8000")
    try:
        port = int(raw)
    except ValueError:
        sys.exit(f"PORT must be an integer, got {raw!r}")
    if not 1 <= port <= 65535:
        sys.exit(f"PORT out of range: {port}")
    sock = _socket(port)
    # One worker, one replica: SQLite WAL on one volume is the store. No
    # --proxy-headers: no forwarded-IP header is trusted (lib/api-proxy.ts).
    uvicorn.run("app.main:app", fd=sock.fileno(), workers=1)


if __name__ == "__main__":
    main()
