#!/usr/bin/env python3
"""One-origin smoke against the WEB origin only (stdlib, demo provider).

Every request goes to --base; the API port is never contacted, so a pass
proves the Next.js proxy, cookie, CSRF, origin guard and unbuffered SSE.

    python3 scripts/smoke_one_origin.py run    --base http://127.0.0.1:3000 --state /tmp/smoke.json
    # restart the API (same database), then:
    python3 scripts/smoke_one_origin.py verify --base http://127.0.0.1:3000 --state /tmp/smoke.json

The state file holds a throwaway demo session cookie (mode 600). Use a temp
path and delete it afterwards; never point this at real user data.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))
    print(f"{'ok ' if ok else 'FAIL'} {name} {detail}".rstrip())
    if not ok:
        raise SystemExit(f"smoke failed: {name} {detail}")


def request(base, method, path, body=None, headers=None, raw=False):
    data = body if raw else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(base + path, data=data, method=method)
    req.add_header("Origin", base)
    if body is not None and not raw:
        req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)  # may replace Origin for the guard test
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def run(base, state_path):
    status, _, body = request(base, "GET", "/")
    check("page loads on web origin", status == 200 and b"MAGO" in body, f"({status})")

    status, _, body = request(base, "GET", "/api/health")
    health = json.loads(body)
    check("dedicated /api/health proxies FastAPI /health",
          status == 200 and health.get("status") == "ok", f"({health})")

    # Origin guard: a foreign Origin header on a mutation is refused. The
    # request itself only ever goes to --base.
    status, _, _ = request(base, "POST", "/api/session",
                           headers={"Origin": "https://not-allowed.invalid"})
    check("foreign Origin refused", status == 403, f"({status})")

    status, headers, body = request(base, "POST", "/api/session")
    cookie = headers.get("Set-Cookie", "")
    session = json.loads(body)
    check("session cookie through proxy",
          status == 200 and cookie.startswith("mago_session=")
          and "HttpOnly" in cookie and "Path=/api" in cookie
          and "SameSite=lax" in cookie.lower().replace("samesite", "SameSite"),
          f"({status})")
    pair = cookie.split(";", 1)[0]
    csrf = session["csrf_token"]
    auth = {"Cookie": pair, "X-CSRF-Token": csrf}

    status, _, _ = request(base, "DELETE", "/api/session", headers={"Cookie": pair})
    check("mutation without CSRF refused", status == 403, f"({status})")

    status, _, _ = request(base, "POST", "/api/session",
                           body=b"x" * (129 * 1024), raw=True)
    check("128KB proxy body cap", status == 413, f"({status})")

    status, _, body = request(base, "POST", "/api/conversations",
                              {"title": "smoke"}, auth)
    cid = json.loads(body)["id"]
    check("conversation created", status == 200, f"({status})")

    # Streaming timing: first bytes must arrive well before the stream ends,
    # or something (compression, proxy, edge) is buffering the SSE.
    req = urllib.request.Request(
        base + "/api/chat/stream", method="POST",
        data=json.dumps({"message": "Tell me about Carthage and Mago",
                         "language": "english", "conversation_id": cid}).encode())
    req.add_header("Origin", base)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept-Encoding", "gzip")  # must still arrive unbuffered
    for key, value in auth.items():
        req.add_header(key, value)
    started = time.monotonic()
    first = None
    chunks = 0
    payload = b""
    with urllib.request.urlopen(req, timeout=60) as r:
        ctype = r.headers.get("Content-Type", "")
        accel = r.headers.get("X-Accel-Buffering", "")
        while True:
            chunk = r.read1(65536)
            if not chunk:
                break
            if first is None:
                first = time.monotonic()
            chunks += 1
            payload += chunk
    ended = time.monotonic()
    text = payload.decode()
    tokens = [json.loads(line[6:]) for line in text.splitlines()
              if line.startswith("data: ")]
    reply = "".join(t.get("token", "") for t in tokens)
    check("SSE content type and anti-buffering header",
          "text/event-stream" in ctype and accel == "no", f"({ctype}, {accel})")
    check("SSE reply complete", bool(reply) and any(t.get("done") for t in tokens))
    check("SSE unbuffered (first chunk before end)",
          first is not None and chunks > 1 and ended - first > 0.05,
          f"(first {first - started:.3f}s, end {ended - started:.3f}s, {chunks} chunks)")

    status, _, body = request(base, "GET", f"/api/conversations/{cid}",
                              headers={"Cookie": pair})
    messages = json.loads(body)["messages"]
    check("conversation persisted", status == 200 and len(messages) == 2
          and messages[1]["content"] == reply, f"({len(messages)} messages)")

    fd = os.open(state_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"cookie": pair, "csrf": csrf, "conversation_id": cid,
                   "reply": reply}, f)
    print(f"state: {state_path}")


def verify(base, state_path):
    with open(state_path) as f:
        state = json.load(f)
    status, _, body = request(base, "GET", "/api/health")
    check("health after restart", status == 200 and json.loads(body)["status"] == "ok")
    status, _, body = request(base, "POST", "/api/session",
                              headers={"Cookie": state["cookie"]})
    check("same session resumed after restart",
          status == 200 and json.loads(body)["csrf_token"] == state["csrf"])
    status, _, body = request(base, "GET",
                              f"/api/conversations/{state['conversation_id']}",
                              headers={"Cookie": state["cookie"]})
    messages = json.loads(body)["messages"] if status == 200 else []
    check("conversation survived restart",
          len(messages) == 2 and messages[1]["content"] == state["reply"],
          f"({status}, {len(messages)} messages)")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("phase", choices=["run", "verify"])
    ap.add_argument("--base", default="http://127.0.0.1:3000")
    ap.add_argument("--state", default="/tmp/mago-smoke-state.json")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    (run if args.phase == "run" else verify)(base, args.state)
    print(f"{args.phase}: {sum(ok for _, ok, _ in CHECKS)}/{len(CHECKS)} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
