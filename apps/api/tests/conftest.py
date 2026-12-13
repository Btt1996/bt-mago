"""Shared authenticated test setup.

The DB path is set before test modules import app.main.  Helpers use the real
session endpoint and CSRF header; production auth is never bypassed.
"""
import os
import tempfile

os.environ.setdefault(
    "MAGO_DB_PATH",
    os.path.join(tempfile.mkdtemp(prefix="mago-api-tests-"), "mago.sqlite3"))


def authenticate(client):
    r = client.post("/api/session")
    assert r.status_code == 200, r.text
    client.headers["X-CSRF-Token"] = r.json()["csrf_token"]
    return client


def clone_auth(source, target):
    target.cookies.set("mago_session", source.cookies.get("mago_session"))
    target.headers["X-CSRF-Token"] = source.headers["X-CSRF-Token"]
    return target
