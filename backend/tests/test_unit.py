import pytest
from fastapi import HTTPException

from app.routes.content import check_position
from app.schemas import Email, TaskEdit


def test_validation():
    assert Email(email=" Hola+Hola@Example.COM ").email == "hola+hola@example.com"
    assert TaskEdit(due_date=None).model_dump(exclude_unset=True) == {"due_date": None}
    with pytest.raises(ValueError):
        TaskEdit(title=None)
    with pytest.raises(ValueError):
        TaskEdit(owner_id="x")
    with pytest.raises(HTTPException):
        check_position(-1, 3)
    check_position(3, 3)


def test_production_settings():
    from app.config import Settings

    config = dict(
        app_env="production",
        frontend_url="https://example.org/kanban/",
        cors_origins="https://example.org",
        mail_from="kanban@example.org",
        mail_provider="resend",
        mail_api_key="test-only",
        database_url="postgresql+psycopg://kanban_app@db.example.org/app?sslmode=verify-full&sslrootcert=root.crt",
    )
    Settings(**config)
    for error in [
        dict(mail_api_key=""),
        dict(mail_provider="mailpit"),
        dict(cors_origins="https://example.org,*"),
        dict(database_url="postgresql+psycopg://db.example.org/app?sslmode=require"),
    ]:
        with pytest.raises(ValueError):
            Settings(**(config | error))
