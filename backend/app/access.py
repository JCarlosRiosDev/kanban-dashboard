"""Autorización por tablero. El bloqueo precede a la consulta de membresía."""

from uuid import UUID

from fastapi import Depends, Header

from .db import database
from .security import current, fail

DB = Depends(database, scope="function")
USER = Depends(current)


def summary(b, user):
    return dict(
        id=b.id,
        name=b.name,
        revision=b.revision,
        kind=b.kind,
        role="owner" if user.id == b.owner_id else "member",
    )


def board(db, bid, user, lock=False):
    b = db.one(
        "SELECT * FROM boards WHERE id=:b" + (" FOR UPDATE" if lock else ""), b=bid
    )
    if not b or not db.one(
        "SELECT 1 FROM members WHERE board_id=:b AND user_id=:u", b=bid, u=user.id
    ):
        fail(404)
    return b


def own(b, user, team=False):
    if b.owner_id != user.id or (team and b.kind != "team"):
        fail(403, "Acción no permitida.")


def read(board_id: UUID, user=USER, db=DB):
    return board(db, board_id, user)


def edit(board_id: UUID, x_board_revision: int = Header(gt=0), user=USER, db=DB):
    b = board(db, board_id, user, True)
    if b.revision != x_board_revision:
        fail(
            409,
            "El tablero cambió. Revisa la nueva posición.",
            "STALE_BOARD",
            revision=b.revision,
        )
    bump(db, b.id)
    return b


def bump(db, bid):
    db.query_sql("UPDATE boards SET revision=revision+1 WHERE id=:b", b=bid)


def team_owner(board_id: UUID, user=USER, db=DB):
    b = board(db, board_id, user, True)
    own(b, user, True)
    return b
