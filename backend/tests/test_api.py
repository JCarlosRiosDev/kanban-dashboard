"""Pruebas sobre PostgreSQL y Mailpit aislados. Cada cuenta usa un correo único."""

import re
import time
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.config import settings
from app.db import Store, engine
from app.main import app
from app.security import passwords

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


def writer(c, t):
    def write(path, data=None, method="POST", status=200, rev=None):
        rev = rev or c.get(t + "/revision").json()["revision"]
        r = c.request(
            method, t + path, json=data, headers={"X-Board-Revision": str(rev)}
        )
        assert r.status_code == status, r.text
        if r.content:
            return r.json()

    return write


def test_p09_p10_p11_p12_p13_p17():
    a = account()
    t = team(a)
    w = writer(a, t)

    def board():
        return a.get(t).json()

    x, y, z = [c["id"] for c in board()["columns"]]
    extra = w("/columns", dict(name="Extra"), status=201)["id"]
    w("/columns/" + extra, dict(position=0), "PATCH")
    assert board()["columns"][0]["id"] == extra
    assert w("/columns/" + z, dict(name="Listo"), "PATCH")["is_done"]
    w("/columns/" + z, None, "DELETE", 409)
    w("/columns/" + y, dict(is_done=True), "PATCH")
    w("/columns/" + z, None, "DELETE", 204)
    paths = [
        "/tasks/"
        + w(
            "/tasks",
            dict(
                column_id=x,
                title=k,
                description="Detalle",
                priority="high",
                due_date="2026-01-02",
            ),
            status=201,
        )["id"]
        for k in "ABC"
    ]
    p, q, r = paths
    w("/columns/" + x, None, "DELETE", 409)
    before = board()
    w(p + "/move", dict(column_id=y, position=5), status=422)
    assert board() == before
    w(r + "/move", dict(column_id=x, position=0))
    assert (
        w(
            q + "/move",
            dict(column_id=y, position=0),
            status=409,
            rev=before["revision"],
        )["error"]["code"]
        == "STALE_BOARD"
    )
    w(q + "/move", dict(column_id=y, position=0))
    assert [[v["title"] for v in col["tasks"]] for col in board()["columns"]] == [
        [],
        ["C", "A"],
        ["B"],
    ]
    w(q, dict(due_date=None), "PATCH")
    subs = [w(q + "/subtasks", dict(title=k), status=201)["id"] for k in "123"]
    for uid in subs[:2]:
        w(q + "/subtasks/" + uid, dict(completed=True), "PATCH")
    assert (
        sum(v["completed"] for v in board()["columns"][2]["tasks"][0]["subtasks"]) == 2
    )
    w(p + "/subtasks/" + subs[0], None, "DELETE", 404)
    w(q + "/subtasks/" + subs[0], dict(title="Otro", completed=False), "PATCH")
    w(q + "/subtasks/" + subs[1], None, "DELETE", 204)
    w(q + "/archive", status=204)
    assert len(a.get(t + "/archive").json()[0]["subtasks"]) == 2
    w("/columns/" + x, dict(is_done=True), "PATCH")
    w("/columns/" + y, None, "DELETE", 204)
    restored = w(q + "/restore", dict(column_id=x))
    assert restored["description"] == "Detalle" and restored["due_date"] is None
    assert len(board()["columns"][1]["tasks"][-1]["subtasks"]) == 2
    assert client().get(t).status_code == 401
    assert (
        "access-control-allow-origin"
        not in a.get(t, headers={"Origin": "https://invalid.example"}).headers
    )


def test_p08_p14():
    a, b, c = account(), account(), account()
    t = team(a)
    w = writer(a, t)
    col = a.get(t).json()["columns"][0]["id"]
    uid = b.get("me").json()["id"]
    p = "/tasks/" + w("/tasks", dict(column_id=col, title="<img>"), status=201)["id"]
    w(p, dict(assignee_id=uid), "PATCH", 422)
    w(p, dict(assignee_id=c.get("me").json()["id"]), "PATCH", 422)
    w(
        p + "/move",
        dict(column_id=c.get(team(c)).json()["columns"][0]["id"], position=0),
        status=404,
    )
    for actor in [a, b]:
        inv = a.post(
            t + "/invitations", json={"email": b.get("me").json()["email"]}
        ).json()
        assert b.post("me/invitations/" + inv["id"] + "/accept").status_code == 200
        writer(b, t)("/members/" + a.get("me").json()["id"], None, "DELETE", 403)
        w(p, dict(assignee_id=uid), "PATCH")
        q = (
            "/tasks/"
            + w(
                "/tasks",
                dict(column_id=col, title="Archivo", assignee_id=uid),
                status=201,
            )["id"]
        )
        w(q + "/archive", status=204)
        writer(actor, t)("/members/" + uid, None, "DELETE", 204)
        assert a.get(t).json()["columns"][0]["tasks"][0]["assignee_id"] is None
        assert all(task["assignee_id"] is None for task in a.get(t + "/archive").json())
        assert b.get(t).status_code == 404
        writer(b, t)(p, dict(title="X"), "PATCH", 404, 1)


def test_p13_concurrent_edits():
    from concurrent.futures import ThreadPoolExecutor

    a = account()
    t = team(a)
    snapshot = a.get(t).json()

    def submit(title):
        return a.post(
            t + "/tasks",
            headers={"X-Board-Revision": str(snapshot["revision"])},
            json={"title": title, "column_id": snapshot["columns"][0]["id"]},
        )

    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(submit, ["Uno", "Dos"]))
    ok, conflict = sorted(responses, key=lambda r: r.status_code)
    assert (ok.status_code, conflict.status_code) == (201, 409)
    final = a.get(t).json()
    assert (
        final["revision"]
        == snapshot["revision"] + 1
        == conflict.json()["error"]["revision"]
    )
    assert [task["id"] for task in final["columns"][0]["tasks"]] == [ok.json()["id"]]


def test_p17_preflight_and_redaction():
    c = client()
    headers = {
        "Origin": settings.cors_origins.split(",")[0],
        "Access-Control-Request-Method": "PATCH",
        "Access-Control-Request-Headers": "authorization,content-type,x-board-revision",
    }
    r = c.options("boards", headers=headers)
    assert (
        r.status_code == 200
        and r.headers["access-control-allow-origin"] == headers["Origin"]
    )
    assert (
        c.options(
            "boards", headers=headers | {"Origin": "https://external.example"}
        ).status_code
        == 400
    )
    r = c.post("auth/login", json={"email": "invalid", "password": PW, "role": "owner"})
    assert r.status_code == 422 and PW not in r.text
