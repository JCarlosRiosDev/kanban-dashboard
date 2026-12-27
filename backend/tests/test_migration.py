"""Migrar una base efímera independiente sin modificar la base de trabajo."""

import os
import subprocess
import sys
from uuid import uuid4

import psycopg
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

from app.models import metadata


def test_blank_database():
    name = "kanban_test_" + uuid4().hex
    url = make_url(dotenv_values(".env")["MIGRATION_DATABASE_URL"])
    assert url.host in ("localhost", "127.0.0.1") and url.username == "migrator"
    env = {
        **os.environ,
        "MIGRATION_DATABASE_URL": url.set(database=name).render_as_string(
            hide_password=False
        ),
    }
    with psycopg.connect(
        host=url.host,
        port=url.port or 5432,
        user="postgres",
        password="local_admin",
        dbname="postgres",
        autocommit=True,
    ) as admin:
        admin.execute(f"CREATE DATABASE {name} OWNER migrator")
        try:
            for _ in range(2):
                subprocess.run(
                    [sys.executable, "-m", "alembic", "upgrade", "head"],
                    env=env,
                    check=True,
                )
            with psycopg.connect(
                host=url.host,
                port=url.port or 5432,
                user="kanban_app",
                password="local_app",
                dbname=name,
            ) as db:
                names = db.execute(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema='kanban'"
                ).fetchall()
                assert {n for (n,) in names} == {
                    t.name for t in metadata.tables.values()
                }
                assert db.execute(
                    "SELECT has_schema_privilege('kanban','CREATE')"
                ).fetchone() == (False,)
        finally:
            admin.execute(f"DROP DATABASE {name}")
