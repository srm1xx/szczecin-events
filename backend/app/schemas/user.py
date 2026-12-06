from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)
    locale: str = Field(default="pl", pattern="^(pl|en)$")


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category_slugs: list[str]
    price_max: Decimal | None
    free_only: bool
    updated_at: datetime


class ProfileUpdate(BaseModel):
    category_slugs: list[str] | None = None
    price_max: Decimal | None = None
    free_only: bool | None = None
    display_name: str | None = Field(default=None, max_length=100)
    locale: str | None = Field(default=None, pattern="^(pl|en)$")


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    display_name: str | None
    locale: str
    role: str
    profile: ProfileOut


class InteractionIn(BaseModel):
    type: str = Field(pattern="^(view|click|save|hide)$")


class SavedOut(BaseModel):
    event_ids: list[uuid.UUID]
