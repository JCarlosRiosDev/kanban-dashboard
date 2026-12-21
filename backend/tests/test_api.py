"""Pruebas sobre PostgreSQL y Mailpit aislados. Cada cuenta usa un correo único."""

import re, time, httpx
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app
from app.db import Store, engine
from app.security import passwords
from app.config import settings

assert (
    settings.app_env == "development"
    and settings.mail_provider == "mailpit"
    and engine.url.host in ("localhost", "127.0.0.1")
)
PW = "una frase de prueba 99"


def address():
    return uuid4().hex + "@example.com"


def client():
    return TestClient(
        app, base_url="http://testserver/api/v1/", client=(uuid4().hex, 123)
    )


def token(email, kind="verify"):
    with httpx.Client(base_url="http://localhost:8025/api/v1/") as m:
        for _ in range(20):
            for msg in m.get("messages").json()["messages"]:
                if msg["To"][0]["Address"] == email:
                    body = m.get("message/" + msg["ID"]).json()["Text"]
                    match = re.search("#" + kind + "=([A-Za-z0-9_-]+)", body)
                    if match:
                        return match[1]
            time.sleep(0.1)
    raise AssertionError("Correo ausente")


def signup(c, email):
    assert (
        c.post(
            "auth/register", json=dict(email=email, password=PW, name="Ana")
        ).status_code
        == 202
    )


def account(email=None):
    c = client()
    email = email or address()
    signup(c, email)
    assert c.post("auth/verify", json=dict(token=token(email))).status_code == 204
    r = c.post("auth/login", json=dict(email=email, password=PW))
    assert r.status_code == 200
    c.headers["Authorization"] = "Bearer " + r.json()["access_token"]
    return c


def test_p01_p02():
    c = client()
    email = address()
    signup(c, email)
    signup(c, email.upper())
    with Store(engine) as db:
        u = db.one("select * from users where email=:e", e=email)
        assert u.password_hash.startswith("$argon2id") and passwords.verify(
            PW, u.password_hash
        )
        assert (
            len(
                db.rows(
                    "select * from boards join members on boards.id=members.board_id join board_columns using(board_id) where owner_id=:u and kind='personal'",
                    u=u.id,
                )
            )
            == 3
        )
    data = dict(email=email, password=PW)
    assert c.post("auth/login", json=data).status_code == 401
    assert c.post("auth/verify", json=dict(token=token(email))).status_code == 204
    c.headers["Authorization"] = (
        "Bearer " + c.post("auth/login", json=data).json()["access_token"]
    )
    assert c.get("me").status_code == 200
    assert c.post("auth/logout").status_code == 204
    assert c.get("me").status_code == 401


def test_p03():
    email = address()
    c = account(email)

    def request():
        assert c.post("auth/forgot-password", json=dict(email=email)).status_code == 202
        return dict(token=token(email, "reset"), password=PW + "!")

    old = request()
    with Store(engine) as db:
        db.query_sql(
            "update account_tokens set expires_at=now()-interval '1 second' where user_id=(select id from users where email=:e)",
            e=email,
        )
        db.commit()
    assert c.post("auth/reset-password", json=old).status_code == 409
    data = request()
    assert c.post("auth/reset-password", json=data).status_code == 204
    assert c.post("auth/reset-password", json=data).status_code == 409
    assert c.get("me").status_code == 401
    assert [
        c.post("auth/login", json=dict(email=email, password=PW)).status_code
        for _ in range(6)
    ] == [401] * 5 + [429]


def team(a):
    return "boards/" + a.post("boards", json={"name": "Equipo"}).json()["id"]


def test_p04_p05_p06_p07(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app import mail

    a, c = account(), account()
    p = "boards/" + a.get("boards").json()[0]["id"]
    assert c.get(p + "/revision").status_code == 404
    email = address()
    data = dict(email=email)
    assert a.post(p + "/invitations", json=data).status_code == 403
    t = team(a)
    team(a)
    i = t + "/invitations"
    with monkeypatch.context() as m:
        m.setattr(mail, "send", lambda *args: "failed")
        r = a.post(i, json=data).json()
        assert r["delivery"] == "failed"
    assert a.post(i + "/" + r["id"] + "/resend").json()["delivery"] == "sent"
    assert a.post(i, json=data).status_code == 409
    b = account(email)
    assert b.get(t + "/revision").status_code == 404
    path = "me/invitations/" + b.get("me/invitations").json()[0]["id"]
    assert c.post(path + "/accept").status_code == 404
    assert b.post(path + "/reject").status_code == 204
    assert b.get(t + "/revision").status_code == 404
    for expired in [False, True]:
        uid = a.post(i, json=data).json()["id"]
        if expired:
            with Store(engine) as db:
                db.query_sql(
                    "update invitations set expires_at=now() where id=:id", id=uid
                )
                db.commit()
        else:
            assert a.delete(i + "/" + uid).status_code == 204
        assert b.post("me/invitations/" + uid + "/accept").status_code == (
            410 if expired else 409
        )
    uid = a.post(i, json=data).json()["id"]
    with ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(
                lambda _: b.post("me/invitations/" + uid + "/accept").status_code,
                range(2),
            )
        ) == [200, 409]
    assert (
        len(b.get("boards").json()) == 2 and b.get(t + "/revision").status_code == 200
    )
