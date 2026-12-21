"""Sesiones opacas y límites compartidos por IP y cuenta."""

from hashlib import sha256
from secrets import token_urlsafe

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer
from pwdlib import PasswordHash

from .db import database

passwords = PasswordHash.recommended()
dummy = passwords.hash(token_urlsafe(32))


def digest(value):
    return sha256(value.encode()).hexdigest()


def fail(status, message="Recurso no encontrado.", code="ERROR", **extra):
    raise HTTPException(status, dict(message=message, code=code, **extra))


def current(
    credentials=Depends(HTTPBearer(auto_error=False)),
    db=Depends(database, scope="function"),
):
    user = (
        db.one(
            """SELECT u.id,u.name,u.email,s.id sid FROM sessions s JOIN users u ON u.id=s.user_id
 WHERE token_digest=:d AND revoked_at IS NULL AND expires_at>clock_timestamp() AND verified_at IS NOT NULL""",
            d=digest(credentials.credentials),
        )
        if credentials
        else None
    )
    if not user:
        fail(401, "Sesión inválida o vencida.")
    return user


def limit(request: Request, email, db):
    db.query_sql("DELETE FROM attempts WHERE expires_at<=now()")
    for key, n in [("ip:" + request.client.host, 30), ("email:" + email, 5)]:
        row = db.one(
            """INSERT INTO attempts(bucket,count,expires_at) VALUES(:key,1,now()+interval '15 minutes')
  ON CONFLICT(bucket) DO UPDATE SET count=attempts.count+1 RETURNING count""",
            key=digest(request.url.path + key),
        )
        if row["count"] > n:
            fail(429, "Demasiados intentos. Espera 15 minutos.")
