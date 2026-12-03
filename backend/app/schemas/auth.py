"""Authentication request/response schemas (matches frontend forms)."""
from typing import Optional

from pydantic import AliasChoices, BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    company: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class LoginJSON(BaseModel):
    model_config = {"populate_by_name": True}

    email: EmailStr
    password: str = Field(..., min_length=1)
    remember_me: bool = Field(
        True, validation_alias=AliasChoices("remember_me", "rememberMe")
    )


class TokenResponse(BaseModel):
    success: bool = True
    token: str
    user: dict


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=6, max_length=128)


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    company: Optional[str] = Field(None, max_length=120)
