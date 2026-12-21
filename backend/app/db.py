"""Una transacción por solicitud y consultas parametrizadas."""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from .config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
    connect_args={
        "options": "-c search_path=kanban -c timezone=UTC",
        "connect_timeout": 5,
        "prepare_threshold": None,
    },
)


class Store(Session):
    def query_sql(self, sql, **params):
        return self.execute(text(sql), params)

    def one(self, sql, **params):
        return self.query_sql(sql, **params).mappings().first()

    def rows(self, sql, **params):
        return [dict(row) for row in self.query_sql(sql, **params).mappings()]


def database():
    with Store(engine) as db:
        yield db
        db.commit()
