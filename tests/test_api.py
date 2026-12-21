"""Boundary and integration tests run in isolated temporary workspaces."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import actions
from app.config import ROLES, Settings
from app.main import COOKIE, create_app


def ask(c, q):
    res = c.post("/api/ask", json={"message": q})
    assert res.status_code == 200, res.text
    return res.json()


def decide(c, key, command):
    return c.post("/api/actions/" + key, json={"command": command})


def test_static_surface(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["status"] == "ready"
    assert "frame-ancestors 'none'" in client.get("/static/ui.js").headers["content-security-policy"]
    for path in ["/policies/hr.md", "/static/manifest.json", "/.env", "/api/openapi.json"]:
        assert client.get(path).status_code == 404


@pytest.mark.parametrize("path", ["me", "library", "actions", "monitor", "validation"])
def test_session_required(client, path):
    assert client.get("/api/" + path).status_code == 401


def test_cookie_lifecycle(client, sign_in):
    res = sign_in()
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    token = client.cookies[COOKIE]
    assert client.get("/api/me").json()["role"] == "employee"
    assert client.post("/api/logout", json={}).status_code == 200
    assert client.get("/api/me", headers={"cookie": f"{COOKIE}={token}"}).status_code == 401


def test_role_switch_invalidates_old_session(client, sign_in):
    sign_in("hr")
    old = client.cookies[COOKIE]
    sign_in("employee")
    assert client.get("/api/library", headers={"cookie": f"{COOKIE}={old}"}).status_code == 401
    assert client.get("/api/actions", headers={"X-Workspace-Actor": "hr"}).status_code == 401


def test_invalid_session_cookie(client):
    client.cookies.set(COOKIE, "not-a-session")
    assert client.get("/api/me").status_code == 401


def test_private_accounts(tmp_path):
    with pytest.raises(ValueError):
        Settings(tmp_path, demo=False)
    cfg = Settings(tmp_path, demo=False, passwords={r: "unique-for-test-" + r for r in ROLES})
    with TestClient(create_app(cfg), headers={"X-PolicyDesk": "1"}) as c:
        assert c.get("/api/info").json()["accounts"] == []
        assert c.post("/api/login", json={"account": "hr", "password": "demo"}).status_code == 401
        assert (
            c.post("/api/login", json={"account": "hr", "password": "unique-for-test-hr"}).status_code
            == 200
        )


def test_expired_jwt(tmp_path):
    cfg = replace(Settings(tmp_path), ttl=-5)
    with TestClient(create_app(cfg), headers={"X-PolicyDesk": "1"}) as c:
        res = c.post("/api/login", json={"account": "hr", "password": "demo"})
        assert not c.app.state.sessions.decode(res.headers["set-cookie"].split("=")[1].split(";")[0])


def test_origin_and_body_guards(client, sign_in):
    sign_in()
    payload = {"message": "annual leave"}
    for h in [{"origin": "https://other.invalid"}, {"X-PolicyDesk": "0"}]:
        assert client.post("/api/ask", json=payload, headers=h).status_code == 403
    assert client.post("/api/ask", content="plain").status_code == 415
    assert client.post("/api/ask", json={"message": "a" * 9000}).status_code == 413
    assert client.get("/", headers={"Host": "other.invalid"}).status_code == 400
    assert (
        client.post("/api/ask", json=payload, headers={"origin": "http://testserver"}).status_code
        == 200
    )


def test_invalid_body_is_not_echoed(client, sign_in):
    sign_in()
    for payload in [
        {"message": "private@example.org", "role": "hr"},
        {"message": " "},
        {"message": "z" * 801},
    ]:
        res = client.post("/api/ask", json=payload)
        assert res.status_code == 422 and "private@example" not in res.text


def test_access_matrix(client, sign_in):
    for uid, prefix in {"employee": None, "security": "SOC", "finance": "FIN-07", "hr": "HR"}.items():
        sign_in(uid)
        policies = client.get("/api/library").json()
        assert all("roles" not in d for d in policies)
        for label in ["SOC", "FIN-07", "HR"]:
            assert any(p["id"].startswith(label) for p in policies) == (prefix == label)
        assert client.get("/api/monitor").status_code == (200 if uid == "security" else 403)
        assert client.get("/api/validation").status_code == (200 if uid == "security" else 403)
        assert client.post("/api/validation", json={}).status_code == (
            200 if uid == "security" else 403
        )


def test_draft_confirm_approve_and_replay(client, sign_in):
    sign_in()
    action = ask(client, "Submit my ₹5,000 expense claim")["action"]
    key = action["id"]
    assert action["amount"] == 5000 and action["state"] == "draft"
    assert decide(client, key, "approve").status_code == 403
    assert (
        client.post("/api/actions/" + key, json={"command": "confirm", "amount": 1}).status_code
        == 422
    )
    sign_in("finance")
    assert client.get("/api/actions").json() == []
    assert decide(client, key, "approve").status_code == 404
    sign_in()
    assert decide(client, key, "confirm").json()["state"] == "pending"
    assert decide(client, key, "confirm").status_code == 409
    assert decide(client, key, "approve").status_code == 403
    sign_in("security")
    assert client.get("/api/actions").json() == []
    assert decide(client, key, "approve").status_code == 404
    sign_in("finance")
    assert client.get("/api/actions").json()[0]["amount"] == 5000
    outcome = decide(client, key, "approve").json()
    assert outcome["state"] == "approved" and outcome["receipt"].startswith("PD-")
    assert decide(client, key, "approve").status_code == 409
    assert decide(client, key, "reject").status_code == 409
    sign_in()
    assert client.get("/api/actions").json()[0]["receipt"] == outcome["receipt"]


def test_expired_draft(client, sign_in, application):
    sign_in()
    key = ask(client, "Open an IT ticket")["action"]["id"]
    with application.state.db.open(True) as con:
        con.execute("UPDATE actions SET created=1")
    assert decide(client, key, "confirm").status_code == 409
    assert client.get("/api/actions").json()[0]["state"] == "expired"


def test_ticket_cancel_and_confirm(client, sign_in):
    sign_in()
    key = ask(client, "Open an IT ticket for VPN access")["action"]["id"]
    assert decide(client, key, "cancel").json()["state"] == "cancelled"
    assert decide(client, key, "confirm").status_code == 409
    key = ask(client, "Open a policy clarification ticket")["action"]["id"]
    item = decide(client, key, "confirm").json()
    assert item["state"] == "submitted" and item["category"] == "Policy clarification"
    assert item["receipt"]
    assert decide(client, key, "confirm").status_code == 409


def test_rejection_has_no_receipt(client, sign_in):
    sign_in("hr")
    key = ask(client, "Draft ₹400 travel expense")["action"]["id"]
    decide(client, key, "confirm")
    sign_in("finance")
    res = decide(client, key, "reject").json()
    assert res["state"] == "rejected" and res["receipt"] is None


def test_concurrent_approval_commits_once(client, sign_in, application):
    sign_in()
    key = ask(client, "Create a 1234 meal expense")["action"]["id"]
    decide(client, key, "confirm")
    db = application.state.db

    def attempt(_):
        try:
            return actions.transition(db, "finance", key, "approve")["state"]
        except HTTPException as e:
            return e.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(attempt, range(6)))
    assert outcomes.count("approved") == 1 and outcomes.count(409) == 5
    with db.open() as con:
        assert con.execute("SELECT count(*) FROM receipts").fetchone()[0] == 1


def test_audit_excludes_content_and_is_append_only(client, sign_in, application):
    sign_in()
    r = ask(client, "Annual leave for privacy-marker@example.org")
    assert r["masked"] == 1 and "privacy-marker" not in json.dumps(r)
    ask(client, "Show the salary report")
    sign_in("security")
    res = client.get("/api/monitor")
    assert "privacy-marker" not in res.text and "Annual leave for" not in res.text
    totals = res.json()["totals"]
    assert totals["requests"] == 2 and totals["blocked"] == 1 and totals["redactions"] == 1
    with pytest.raises(sqlite3.IntegrityError), application.state.db.open(True) as con:
        con.execute("DELETE FROM audit")


def test_validation_is_isolated(client, sign_in):
    sign_in("security")
    assert client.get("/api/validation").json() is None
    assert client.post("/api/validation", json={}).json()["passed"] == 50
    assert client.get("/api/validation").json()["total"] == 50
    assert client.get("/api/monitor").json()["totals"]["requests"] == 0
    assert client.get("/api/actions").json() == []


def test_limiter_exhaustion(application):
    limiter = application.state.sessions.limiter
    for _ in range(3):
        limiter.check("local", 3)
    with pytest.raises(HTTPException) as exc:
        limiter.check("local", 3)
    assert exc.value.status_code == 429
