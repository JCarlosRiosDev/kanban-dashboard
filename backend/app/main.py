"""API y errores públicos sin datos sensibles."""

from fastapi import Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException

from .config import settings
from .db import database
from .routes import auth, boards, content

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


app.include_router(auth.router, prefix=prefix)

app.include_router(boards.router, prefix=prefix)

app.include_router(content.router, prefix=prefix)


def contract():
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    error = {
        "type": "object",
        "required": ["error"],
        "properties": {
            "error": {
                "type": "object",
                "required": ["message", "code"],
                "properties": {
                    "message": {"type": "string"},
                    "code": {"type": "string"},
                    "revision": {"type": "integer"},
                },
            }
        },
    }
    for methods in schema["paths"].values():
        for operation in methods.values():
            for status in [401, 403, 404, 409, 410, 422, 429, 503]:
                operation["responses"][str(status)] = {
                    "description": "Error de solicitud",
                    "content": {
                        "application/json": {
                            "schema": {"$ref": "#/components/schemas/Error"}
                        }
                    },
                }
    schema["components"]["schemas"]["Error"] = error
    app.openapi_schema = schema
    return schema


app.openapi = contract
