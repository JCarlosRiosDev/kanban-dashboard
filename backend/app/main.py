"""API y errores públicos sin datos sensibles."""

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from .config import settings
from .db import database

app = FastAPI(title="Kanban")
prefix = "/api/v1"
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_methods=["GET", "POST", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Board-Revision"],
)


@app.exception_handler(HTTPException)
@app.exception_handler(RequestValidationError)
@app.exception_handler(SQLAlchemyError)
async def handle(request, exc):
    if isinstance(exc, HTTPException):
        status = exc.status_code
        detail = (
            exc.detail
            if isinstance(exc.detail, dict)
            else dict(code="HTTP_ERROR", message=exc.detail)
        )
    elif isinstance(exc, RequestValidationError):
        status, detail = (
            422,
            dict(code="INVALID", message="Revisa los campos enviados."),
        )
    elif isinstance(exc, IntegrityError):
        status, detail = 409, dict(code="CONFLICT", message="Conflicto de datos.")
    else:
        status, detail = (
            503,
            dict(code="UNAVAILABLE", message="Base de datos no disponible."),
        )
    return JSONResponse({"error": detail}, status_code=status)


@app.get(prefix + "/health")
def health():
    return {"ok": True}


@app.get(prefix + "/ready")
def ready(db=Depends(database, scope="function")):
    db.one("SELECT 1")
    return health()


from .routes import auth

app.include_router(auth.router, prefix=prefix)
from .routes import boards

app.include_router(boards.router, prefix=prefix)
