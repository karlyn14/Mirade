"""Sign-in: one local account, sessions, and what is public versus protected on the server."""
import os
import pytest
from fastapi.testclient import TestClient
from mirade.auth import Accounts, AuthError
from mirade.live import Engine
from mirade.live_server import create_live_app
from mirade.provider import CachedProvider
from mirade.storage import Store

TOKEN = "t" * 20
ROOT = os.path.dirname(os.path.dirname(__file__))
PW = "correct horse battery"


def make(tmp_path, accounts=True):
    class M:
        def complete(self, *a, **k):
            raise RuntimeError("no model in this test")
    eng = Engine(":memory:", save_dir=str(tmp_path / "w"), provider=CachedProvider(Store(":memory:"), M(), "live", 10), start_thread=False,
                 scenario_dir=os.path.join(ROOT, "benchmark/scenarios"))
    acc = Accounts(":memory:") if accounts else None
    return TestClient(create_live_app(eng, TOKEN, os.path.join(ROOT, "dashboard"), acc), base_url="http://127.0.0.1:8000", follow_redirects=False), acc


def test_password_is_hashed_and_rules():
    a = Accounts(":memory:")
    assert a.register("karlyn", PW) == {"id": 1, "name": "karlyn"}
    assert all(PW.encode() not in bytes(r[0]) for r in a.db.execute("SELECT hash FROM users").fetchall())
    a2 = Accounts(":memory:")
    for bad in (("ab", PW), ("new user", PW), ("okname", "short"), ("Okname12345", "okname12345")):
        with pytest.raises(AuthError):
            a2.register(*bad)
    assert a2.count() == 0
    with pytest.raises(AuthError):
        a.login("karlyn", "wrong password!")
    assert a.login("KARLYN", PW)["name"] == "karlyn"


def test_only_one_account_can_ever_exist():
    a = Accounts(":memory:"); a.register("karlyn", PW)
    with pytest.raises(AuthError, match="already exists"):
        a.register("someone", PW)
    assert a.count() == 1
    assert not hasattr(a, "users")


def test_lockout_after_repeated_failures():
    a = Accounts(":memory:"); a.register("karlyn", PW)
    for _ in range(5):
        with pytest.raises(AuthError):
            a.login("karlyn", "nope nope nope", "1.2.3.4")
    with pytest.raises(AuthError, match="Too many"):
        a.login("karlyn", PW, "1.2.3.4")


def test_reset_password_keeps_the_account_and_ends_sessions(tmp_path):
    path = str(tmp_path / "accounts.db")
    a = Accounts(path); a.register("karlyn", PW)
    tok = a.new_session(1); assert a.user_for(tok)
    with pytest.raises(AuthError, match="no account"):
        Accounts(":memory:").reset_password("a brand new password")
    with pytest.raises(AuthError):
        a.reset_password("short")
    assert a.reset_password("a brand new password") == "karlyn"
    assert a.user_for(tok) is None                              # signed out everywhere
    with pytest.raises(AuthError):
        a.login("karlyn", PW)
    assert Accounts(path).login("karlyn", "a brand new password")["name"] == "karlyn"
    assert Accounts(path).count() == 1


def test_public_and_protected_routes(tmp_path):
    c, _ = make(tmp_path)
    for url in ("/", "/example", "/research", "/research/chats", "/research/chats/x", "/research/experiments", "/dash/data.json", "/dash/index.html"):
        assert c.get(url).status_code == 200, url
    assert "__TOKEN__" not in c.get("/example").text and TOKEN not in c.get("/example").text
    assert 'content="live"' in c.get("/").text
    for url in ("/monitor", "/monitor/new", "/monitor/abc123"):
        r = c.get(url)
        assert r.status_code == 303 and r.headers["location"].startswith("/?next=/monitor"), url
    assert c.get("/api/live").status_code == 401 and c.get("/api/health").status_code == 401 and c.get("/api/recorded").status_code == 401
    assert c.get("/api/auth/state").json() == {"login_required": True, "has_account": False, "signed_in": False, "name": None}
    assert c.get("/api/auth/me").status_code == 401


def test_register_sign_in_out_and_next(tmp_path):
    c, _ = make(tmp_path)
    r = c.post("/api/auth/register", json={"username": "karlyn", "password": PW})
    assert r.status_code == 201 and r.json() == {"name": "karlyn"}
    ck = r.headers["set-cookie"].lower()
    assert "httponly" in ck and "samesite=strict" in ck
    assert c.get("/monitor/new").status_code == 200 and TOKEN in c.get("/monitor").text
    assert c.get("/api/live").status_code == 200
    assert c.get("/api/auth/state").json()["signed_in"] is True
    assert c.post("/api/live", json={"task": "x"}).status_code == 403          # writes still need the page token
    assert c.post("/api/auth/logout").status_code == 200
    assert c.get("/monitor").status_code == 303 and c.get("/api/live").status_code == 401
    # a second person cannot register
    again = c.post("/api/auth/register", json={"username": "other", "password": PW})
    assert again.status_code == 400 and "already exists" in again.json()["detail"]
    # wrong password and unknown user give the same message
    bad = c.post("/api/auth/login", json={"username": "karlyn", "password": "wrong wrong wrong"})
    none = c.post("/api/auth/login", json={"username": "nobody", "password": PW})
    assert bad.status_code == none.status_code == 401 and bad.json() == none.json() == {"detail": "Wrong username or password."}
    assert c.post("/api/auth/login", json={"username": "karlyn", "password": PW}).status_code == 200


def test_agents_with_the_token_still_work_without_a_browser_session(tmp_path):
    c, acc = make(tmp_path)
    acc.register("karlyn", PW)
    assert c.get("/api/live", headers={"x-mirade-token": TOKEN}).status_code == 200
    assert c.get("/monitor", headers={"x-mirade-token": TOKEN}).status_code == 303        # pages still need a sign-in
    assert c.get("/api/live", headers={"x-mirade-token": "wrong"}).status_code == 401


def test_cross_site_and_bad_host_are_refused(tmp_path):
    c, _ = make(tmp_path)
    r = c.post("/api/auth/register", json={"username": "karlyn", "password": PW}, headers={"origin": "http://evil.example"})
    assert r.status_code == 403
    assert c.get("/", headers={"host": "evil.example"}).status_code == 400


def test_login_can_be_turned_off(tmp_path):
    c, _ = make(tmp_path, accounts=False)
    assert c.get("/monitor").status_code == 200 and c.get("/api/live").status_code == 200
    assert c.get("/api/auth/state").json()["login_required"] is False
