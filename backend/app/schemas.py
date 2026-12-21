"""Validación de entradas sin normalizar contraseñas."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    StringConstraints,
    model_validator,
)

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]
Password = Annotated[str, StringConstraints(min_length=15, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Named(Input):
    name: Name


class Email(Input):
    email: Annotated[
        EmailStr, AfterValidator(str.lower), StringConstraints(max_length=254)
    ]


class Login(Email):
    password: Password


class Registration(Login, Named):
    pass


class Token(Input):
    token: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class Reset(Token):
    password: Password


class Changes(Input):
    @model_validator(mode="after")
    def valid_patch(self):
        if not self.model_fields_set or any(
            getattr(self, k) is None and k not in ("due_date", "assignee_id")
            for k in self.model_fields_set
        ):
            raise ValueError("Cambio inválido")
        return self


ColumnName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
]
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Priority = Literal["low", "medium", "high"]


class Column(Input):
    name: ColumnName


class ColumnEdit(Changes):
    name: ColumnName | None = None
    position: int | None = None
    is_done: Literal[True] | None = None


class Destination(Input):
    column_id: UUID


class Move(Destination):
    position: int


class Task(Destination):
    title: Title
    description: Description = ""
    priority: Priority = "medium"
    assignee_id: UUID | None = None
    due_date: date | None = None


class TaskEdit(Changes):
    title: Title | None = None
    description: Description | None = None
    priority: Priority | None = None
    assignee_id: UUID | None = None
    due_date: date | None = None


class Sub(Input):
    title: Title


class SubEdit(Changes):
    title: Title | None = None
    completed: bool | None = None
