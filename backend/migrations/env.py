import os

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv(".env")
with create_engine(os.environ["MIGRATION_DATABASE_URL"]).begin() as db:
    db.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS kanban")
    context.configure(connection=db, version_table_schema="kanban")
    with context.begin_transaction():
        context.run_migrations()
