"""Operaciones de dominio dentro de la transacción del solicitante."""


def create_board(db, owner, name, kind="team"):
    board = db.one(
        """INSERT INTO boards(owner_id,name,kind) VALUES(:owner,:name,:kind)
 RETURNING id,name,kind,revision,'owner' AS role""",
        owner=owner,
        name=name,
        kind=kind,
    )
    db.query_sql(
        "INSERT INTO members(board_id,user_id) VALUES(:b,:u)", b=board.id, u=owner
    )
    db.query_sql(
        """INSERT INTO board_columns(board_id,name,position,is_done) VALUES
 (:b,'To Do',0,false),(:b,'Doing',1,false),(:b,'Done',2,true)""",
        b=board.id,
    )
    return dict(board)
