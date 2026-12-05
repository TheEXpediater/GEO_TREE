from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)
    # Android keeps the backward-compatible default. The web portal sends "web", so a Field
    # Tester account is refused there while the same identity still works in the Android app.
    platform: Literal["android", "web"] = "android"


class UserOut(BaseModel):
    email: str
    display_name: str
    role: str | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserOut
