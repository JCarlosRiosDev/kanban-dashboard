"""Alta, verificación y recuperación con bloqueo por usuario."""

from secrets import token_urlsafe

from fastapi import APIRouter, Depends, Request

from .. import mail
from .. import schemas as s
from ..config import settings
from ..db import database
from ..security import current, digest, dummy, fail, limit, passwords
from ..services import create_board

router = APIRouter()
generic = {"message": "Si corresponde, recibirás un correo."}


def issue(db, user, purpose):
    token = token_urlsafe(32)
    db.query_sql(
        "UPDATE account_tokens SET used_at=now() WHERE user_id=:u AND purpose=:p AND used_at IS NULL",
        u=user.id,
        p=purpose,
    )
    db.query_sql(
        """INSERT INTO account_tokens(user_id,purpose,token_digest,expires_at)
 VALUES(:u,:p,:d,now()+:minutes * interval '1 minute')""",
        u=user.id,
        p=purpose,
        d=digest(token),
        minutes=1440 if purpose == "verify" else 30,
    )
    db.commit()
    mail.send(
        user.email,
        "Verificar correo" if purpose == "verify" else "Restablecer contraseña",
        f"{settings.frontend_url}#{purpose}={token}",
    )


@router.post("/auth/register", status_code=202)
def register(
    data: s.Registration, request: Request, db=Depends(database, scope="function")
):
    limit(request, data.email, db)
    user = db.one(
        """INSERT INTO users(name,email,password_hash) VALUES(:name,:email,:ph)
 ON CONFLICT(email) DO NOTHING RETURNING id,email""",
        name=data.name,
        email=data.email,
        ph=passwords.hash(data.password),
    )
    if user:
        create_board(db, user.id, "Mi tablero", "personal")
        issue(db, user, "verify")
    return generic


@router.post("/auth/resend-verification", status_code=202)
@router.post("/auth/forgot-password", status_code=202)
def resend(data: s.Email, request: Request, db=Depends(database, scope="function")):
    limit(request, data.email, db)
    reset = request.url.path.endswith("password")
    user = db.one("SELECT * FROM users WHERE email=:email FOR UPDATE", email=data.email)
    if user and bool(user.verified_at) == reset:
        issue(db, user, "reset" if reset else "verify")
    return generic


def consume(db, token, purpose):
    params = dict(d=digest(token), p=purpose)
    db.one(
        """SELECT u.id FROM users u JOIN account_tokens t ON t.user_id=u.id
 WHERE token_digest=:d AND purpose=:p FOR UPDATE OF u""",
        **params,
    )
    row = db.one(
        """UPDATE account_tokens SET used_at=now() WHERE token_digest=:d AND purpose=:p
 AND used_at IS NULL AND expires_at>clock_timestamp() RETURNING user_id""",
        **params,
    )
    if not row:
        fail(409, "Enlace vencido o utilizado.")
    return row.user_id


@router.post("/auth/verify", status_code=204)
def verify(data: s.Token, db=Depends(database, scope="function")):
    db.query_sql(
        "UPDATE users SET verified_at=now() WHERE id=:u",
        u=consume(db, data.token, "verify"),
    )


@router.post("/auth/reset-password", status_code=204)
def reset(data: s.Reset, db=Depends(database, scope="function")):
    uid = consume(db, data.token, "reset")
    db.query_sql(
        "UPDATE users SET password_hash=:ph WHERE id=:u",
        u=uid,
        ph=passwords.hash(data.password),
    )
    db.query_sql("UPDATE sessions SET revoked_at=now() WHERE user_id=:u", u=uid)


@router.post("/auth/login")
def login(data: s.Login, request: Request, db=Depends(database, scope="function")):
    limit(request, data.email, db)
    user = db.one("SELECT * FROM users WHERE email=:email FOR UPDATE", email=data.email)
    if (
        not passwords.verify(data.password, user.password_hash if user else dummy)
        or not user
        or not user.verified_at
    ):
        db.commit()
        fail(401, "Credenciales inválidas o correo sin verificar.")
    db.rollback()  # un ingreso válido no consume intentos
    user = db.one(
        "SELECT * FROM users WHERE id=:u AND password_hash=:ph FOR UPDATE",
        u=user.id,
        ph=user.password_hash,
    )
    if not user:
        fail(401, "Credenciales inválidas.")
    token = token_urlsafe(32)
    session = db.one(
        """INSERT INTO sessions(user_id,token_digest,expires_at) VALUES(:u,:d,now()+interval '8 hours') RETURNING expires_at""",
        u=user.id,
        d=digest(token),
    )
    db.commit()
    return dict(access_token=token, expires_at=session.expires_at, user=me(user))


@router.get("/me")
def me(user=Depends(current)):
    return {k: user[k] for k in ("id", "name", "email")}


@router.post("/auth/logout", status_code=204)
def logout(user=Depends(current), db=Depends(database, scope="function")):
    db.query_sql("UPDATE sessions SET revoked_at=now() WHERE id=:s", s=user.sid)
