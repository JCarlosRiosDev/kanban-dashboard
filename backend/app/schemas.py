"""Validación de entradas sin normalizar contraseñas."""

from typing import Annotated
from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints, AfterValidator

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
