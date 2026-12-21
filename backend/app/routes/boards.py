"""Tableros, miembros e invitaciones con aceptación explícita."""

from uuid import UUID

from fastapi import APIRouter, Depends

from .. import mail
from ..access import DB, USER, bump, edit, own, read, summary, team_owner
from ..config import settings
from ..schemas import Email, Named
from ..security import fail
from ..services import create_board

router = APIRouter()
B = "/boards/{board_id}"
INVITES = B + "/invitations"
M = "/me/invitations"


@router.get("/boards")
def boards(user=USER, db=DB):
    return [
        summary(b, user)
        for b in db.query_sql(
            "SELECT b.* FROM boards b JOIN members m ON b.id=m.board_id WHERE m.user_id=:u ORDER BY b.created_at",
            u=user.id,
        )
    ]


@router.post("/boards", status_code=201)
def create(data: Named, user=USER, db=DB):
    return create_board(db, user.id, data.name)


@router.get(B + "/revision")
def revision(b=Depends(read)):
    return dict(revision=b.revision)


@router.patch(B)
def rename(data: Named, b=Depends(edit), user=USER, db=DB):
    own(b, user, True)
    return summary(
        db.one(
            "UPDATE boards SET name=:n WHERE id=:b RETURNING *", n=data.name, b=b.id
        ),
        user,
    )


@router.delete(B + "/members/{user_id}", status_code=204)
def remove(user_id: UUID, b=Depends(edit), user=USER, db=DB):
    if user_id == b.owner_id or (user.id != b.owner_id and user.id != user_id):
        fail(403, "No puedes retirar a esa persona.")
    db.query_sql(
        "UPDATE tasks SET assignee_id=NULL,updated_at=now() WHERE board_id=:b AND assignee_id=:u",
        b=b.id,
        u=user_id,
    )
    if not db.one(
        "DELETE FROM members WHERE board_id=:b AND user_id=:u RETURNING user_id",
        b=b.id,
        u=user_id,
    ):
        fail(404)


@router.get(INVITES)
def history(b=Depends(read), user=USER, db=DB):
    own(b, user, True)
    rows = db.rows(
        "SELECT *,expires_at<=now() AS expired FROM invitations WHERE board_id=:b ORDER BY created_at DESC",
        b=b.id,
    )
    for row in rows:
        if row.pop("expired") and row["status"] == "pending":
            row["status"] = "expired"
    return rows


def deliver(db, b, user, inv):
    db.commit()
    delivery = mail.send(
        inv.email,
        "Invitación a Kanban",
        f"{user.name} te invita a {b.name}. Vence el {inv.expires_at} UTC.\n{settings.frontend_url}#invitaciones",
    )
    return dict(
        db.one(
            "UPDATE invitations SET delivery=:d WHERE id=:i RETURNING *",
            i=inv.id,
            d=delivery,
        )
    )


@router.post(INVITES, status_code=201)
def invite(data: Email, b=Depends(team_owner), user=USER, db=DB):
    db.query_sql(
        "UPDATE invitations SET status='expired' WHERE board_id=:b AND expires_at<=clock_timestamp() AND status='pending'",
        b=b.id,
    )
    if db.one(
        """SELECT 1 FROM users u JOIN members m ON m.user_id=u.id WHERE m.board_id=:b AND u.email=:e
 UNION ALL SELECT 1 FROM invitations WHERE board_id=:b AND email=:e AND status='pending'""",
        b=b.id,
        e=data.email,
    ):
        fail(409, "Ya es miembro o tiene una invitación pendiente.")
    inv = db.one(
        """INSERT INTO invitations(board_id,email,invited_by,expires_at) VALUES(:b,:e,:u,now()+interval '7 days') RETURNING *""",
        b=b.id,
        e=data.email,
        u=user.id,
    )
    return deliver(db, b, user, inv)


def pending(db, bid, i, email=None):
    inv = db.one(
        "SELECT *,expires_at<=clock_timestamp() AS expired FROM invitations WHERE board_id=:b AND id=:i FOR UPDATE",
        b=bid,
        i=i,
    )
    if not inv or (email and inv.email != email):
        fail(404)
    if inv.status == "expired" or (inv.status == "pending" and inv.expired):
        fail(410, "Invitación vencida.")
    if inv.status != "pending":
        fail(409, "Invitación cerrada.")
    return inv


@router.post(INVITES + "/{id}/resend", status_code=202)
def resend(id: UUID, b=Depends(team_owner), user=USER, db=DB):
    return deliver(db, b, user, pending(db, b.id, id))


def close(db, i, status):
    db.query_sql(
        "UPDATE invitations SET status=:s,responded_at=now() WHERE id=:i", i=i, s=status
    )


@router.delete(INVITES + "/{id}", status_code=204)
def revoke(id: UUID, b=Depends(team_owner), db=DB):
    close(db, pending(db, b.id, id).id, "revoked")


@router.get(M)
def inbox(user=USER, db=DB):
    return db.rows(
        """SELECT i.id,b.name board_name,u.name inviter_name,i.expires_at FROM invitations i
 JOIN boards b ON b.id=i.board_id JOIN users u ON u.id=i.invited_by
 WHERE i.email=:e AND status='pending' AND expires_at>now()""",
        e=user.email,
    )


def recipient(id: UUID, user=USER, db=DB):
    b = db.one(
        """SELECT b.id FROM boards b JOIN invitations i ON b.id=i.board_id
 WHERE i.id=:i AND i.email=:e AND b.kind='team' FOR UPDATE OF b""",
        i=id,
        e=user.email,
    )
    if not b:
        fail(404)
    return pending(db, b.id, id, user.email)


@router.post(M + "/{id}/accept")
def accept(inv=Depends(recipient), user=USER, db=DB):
    db.query_sql(
        "INSERT INTO members(board_id,user_id) VALUES(:b,:u)", b=inv.board_id, u=user.id
    )
    close(db, inv.id, "accepted")
    bump(db, inv.board_id)
    return dict(board_id=inv.board_id)


@router.post(M + "/{id}/reject", status_code=204)
def reject(inv=Depends(recipient), db=DB):
    close(db, inv.id, "rejected")
