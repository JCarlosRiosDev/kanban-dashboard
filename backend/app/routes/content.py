"""Contenido ordenado. Las restricciones diferidas permiten desplazar rangos en una transacción."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select

from .. import schemas as s
from ..access import DB, USER, edit, own, read, summary
from ..models import columns, subtasks, tasks
from ..security import fail
from .boards import B

router = APIRouter()
C = B + "/columns"
T = B + "/tasks/{task_id}"
S = T + "/subtasks"


def result(db, stmt, table):
    return dict(db.execute(stmt.returning(table)).mappings().one())


def find(db, table, key, parent):
    row = db.execute(select(table).where(table.c.id == key, parent)).mappings().first()
    if not row:
        fail(404)
    return row


def count(db, parent):
    return db.scalar(select(func.count()).where(parent))


def shift(db, table, parent, start, step):
    pos = table.c.position
    db.execute(table.update().where(parent, pos >= start).values(position=pos + step))


def check_position(index, length):
    if not 0 <= index <= length:
        fail(422, "Posición fuera del rango.")


def assignment(db, b, uid):
    if uid and (
        b.kind == "personal"
        or not db.one(
            "SELECT 1 FROM members WHERE board_id=:b AND user_id=:u", b=b.id, u=uid
        )
    ):
        fail(422, "Responsable no válido.")


def active(task_id: UUID, b=Depends(edit), db=DB):
    row = find(db, tasks, task_id, tasks.c.board_id == b.id)
    if row.archived_at:
        fail(409, "Tarea archivada.")
    return row


def listing(db, b, archived=False):
    rows = db.rows(
        """SELECT t.*,coalesce((SELECT jsonb_agg(s ORDER BY s.position) FROM subtasks s WHERE s.task_id=t.id),'[]') subtasks
 FROM tasks t WHERE board_id=:b AND (archived_at IS NOT NULL)=:a ORDER BY position,archived_at DESC""",
        b=b.id,
        a=archived,
    )
    return rows


@router.get(B)
def snapshot(b=Depends(read), user=USER, db=DB):
    members = db.rows(
        """SELECT u.id,u.name, CASE WHEN u.id=:owner THEN 'owner' ELSE 'member' END role
 FROM users u JOIN members m ON m.user_id=u.id WHERE board_id=:b ORDER BY u.name""",
        owner=b.owner_id,
        b=b.id,
    )
    cols = {
        c["id"]: dict(c, tasks=[])
        for c in db.rows(
            "SELECT * FROM board_columns WHERE board_id=:b ORDER BY position", b=b.id
        )
    }
    for t in listing(db, b):
        cols[t["column_id"]]["tasks"].append(t)
    return dict(**summary(b, user), members=members, columns=list(cols.values()))


@router.get(B + "/archive")
def archive_list(b=Depends(read), db=DB):
    return listing(db, b, True)


def manage(b=Depends(edit), user=USER):
    own(b, user)
    return b


@router.post(C, status_code=201)
def new_column(data: s.Column, b=Depends(manage), db=DB):
    return result(
        db,
        columns.insert().values(
            name=data.name,
            board_id=b.id,
            position=count(db, columns.c.board_id == b.id),
        ),
        columns,
    )


@router.patch(C + "/{id}")
def change_column(id: UUID, data: s.ColumnEdit, b=Depends(manage), db=DB):
    parent = columns.c.board_id == b.id
    col = find(db, columns, id, parent)
    if data.position is not None:
        check_position(data.position, count(db, parent) - 1)
        shift(db, columns, parent, col.position + 1, -1)
        shift(db, columns, parent, data.position, 1)
    if data.is_done:
        db.execute(
            columns.update().where(parent, columns.c.is_done).values(is_done=False)
        )
    return result(
        db,
        columns.update()
        .where(columns.c.id == id)
        .values(**data.model_dump(exclude_unset=True)),
        columns,
    )


@router.delete(C + "/{id}", status_code=204)
def remove_column(id: UUID, b=Depends(manage), db=DB):
    parent = columns.c.board_id == b.id
    col = find(db, columns, id, parent)
    if col.is_done or count(db, tasks.c.column_id == id):
        fail(409, "Solo puedes eliminar columnas vacías que no sean finales.")
    db.execute(columns.delete().where(columns.c.id == id))
    shift(db, columns, parent, col.position + 1, -1)


def destination(db, b, cid):
    find(db, columns, cid, columns.c.board_id == b.id)
    return count(db, tasks.c.column_id == cid)


@router.post(B + "/tasks", status_code=201)
def new_task(data: s.Task, b=Depends(edit), user=USER, db=DB):
    assignment(db, b, data.assignee_id)
    return result(
        db,
        tasks.insert().values(
            **data.model_dump(),
            board_id=b.id,
            creator_id=user.id,
            position=destination(db, b, data.column_id),
        ),
        tasks,
    )


def update_task(db, t, **fields):
    return result(
        db,
        tasks.update()
        .where(tasks.c.id == t.id)
        .values(**fields, updated_at=func.now()),
        tasks,
    )


@router.patch(T)
def change_task(data: s.TaskEdit, t=Depends(active), b=Depends(edit), db=DB):
    assignment(db, b, data.assignee_id)
    return update_task(db, t, **data.model_dump(exclude_unset=True))


@router.post(T + "/move")
def move(data: s.Move, t=Depends(active), b=Depends(edit), db=DB):
    length = destination(db, b, data.column_id) - int(t.column_id == data.column_id)
    shift(db, tasks, tasks.c.column_id == t.column_id, t.position + 1, -1)
    check_position(data.position, length)
    shift(db, tasks, tasks.c.column_id == data.column_id, data.position, 1)
    return update_task(db, t, **data.model_dump())


@router.post(T + "/archive", status_code=204)
def archive(t=Depends(active), db=DB):
    update_task(db, t, column_id=None, position=None, archived_at=func.now())
    shift(db, tasks, tasks.c.column_id == t.column_id, t.position + 1, -1)


@router.post(T + "/restore")
def restore(task_id: UUID, data: s.Destination, b=Depends(edit), db=DB):
    t = find(db, tasks, task_id, tasks.c.board_id == b.id)
    if not t.archived_at:
        fail(409, "La tarea está activa.")
    return update_task(
        db,
        t,
        column_id=data.column_id,
        position=destination(db, b, data.column_id),
        archived_at=None,
    )


@router.post(S, status_code=201)
def add_sub(data: s.Sub, t=Depends(active), db=DB):
    update_task(db, t)
    return result(
        db,
        subtasks.insert().values(
            task_id=t.id,
            title=data.title,
            position=count(db, subtasks.c.task_id == t.id),
        ),
        subtasks,
    )


@router.patch(S + "/{id}")
def edit_sub(id: UUID, data: s.SubEdit, t=Depends(active), db=DB):
    find(db, subtasks, id, subtasks.c.task_id == t.id)
    update_task(db, t)
    return result(
        db,
        subtasks.update()
        .where(subtasks.c.id == id)
        .values(**data.model_dump(exclude_unset=True)),
        subtasks,
    )


@router.delete(S + "/{id}", status_code=204)
def delete_sub(id: UUID, t=Depends(active), db=DB):
    parent = subtasks.c.task_id == t.id
    sub = find(db, subtasks, id, parent)
    update_task(db, t)
    db.execute(subtasks.delete().where(subtasks.c.id == id))
    shift(db, subtasks, parent, sub.position + 1, -1)
