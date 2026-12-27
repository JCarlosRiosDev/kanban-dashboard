"""Diez identidades autenticadas, cinco rondas por cliente tras calentamiento."""

from concurrent.futures import ThreadPoolExecutor
from statistics import quantiles
from time import perf_counter

from test_api import Store, account, address, engine, team


def test_load():
    a = account()
    t = team(a)
    b = t.split("/")[1]
    clients = [a]
    for _ in range(9):
        email = address()
        c = account(email)
        inv = a.post(t + "/invitations", json=dict(email=email)).json()
        assert c.post("me/invitations/" + inv["id"] + "/accept").status_code == 200
        clients.append(c)
    with Store(engine) as db:
        db.one("SELECT id FROM boards WHERE id=:b FOR UPDATE", b=b)
        db.query_sql(
            """INSERT INTO tasks(board_id,column_id,title,position,creator_id)
 SELECT c.board_id,c.id,'Tarea '||i,i,owner_id FROM board_columns c JOIN boards b ON b.id=c.board_id CROSS JOIN generate_series(0,99) i WHERE c.board_id=:b""",
            b=b,
        )
        db.query_sql(
            """INSERT INTO subtasks(task_id,title,position)
 SELECT id,'Subtarea '||i,i FROM tasks CROSS JOIN generate_series(0,2) i WHERE board_id=:b""",
            b=b,
        )
        db.query_sql("update boards set revision=revision+1 where id=:b", b=b)
        db.commit()

    def read(c):
        start = perf_counter()
        r = c.get(t)
        elapsed = perf_counter() - start
        assert r.status_code == 200
        assert (
            sum(
                len(task["subtasks"])
                for col in r.json()["columns"]
                for task in col["tasks"]
            )
            == 900
        )
        return elapsed

    read(a)
    with ThreadPoolExecutor(10) as pool:
        values = list(pool.map(read, clients * 5))
    p95 = quantiles(values, n=100, method="inclusive")[94]
    print("p95", round(p95, 3), "s")
    assert p95 < 1
