"""Auth routes: register, login, logout, me, forgot/reset password."""
from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.config.database import get_db
from app.dependencies.auth import get_current_user, user_to_dict
from app.models import new_user
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginJSON,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
)
from app.utils.errors import fail, ok
from app.utils.security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
users_router = APIRouter(prefix="/api/users", tags=["Users"])

COOKIE_NAME = "resumeiq_token"


def _issue(response: Response, user_id: str, remember: bool) -> str:
    token = create_access_token(user_id)
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        max_age=30 * 24 * 3600 if remember else None,
    )
    return token


@router.post("/register", description="Create a recruiter account (matches SignupPage).")
async def register(payload: RegisterRequest, response: Response, db=Depends(get_db)):
    existing = await db.users.find_one({"email": payload.email.lower()})
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    user_doc = new_user(payload.name, payload.email, hash_password(payload.password), payload.company)
    result = await db.users.insert_one(user_doc)
    user_doc["_id"] = result.inserted_id
    token = _issue(response, str(result.inserted_id), remember=True)
    return ok({"token": token, "user": user_to_dict(user_doc)})


@router.post("/login", description="Login with JSON {email, password} or OAuth2 form (Swagger 'Authorize' works).")
async def login(
    request: Request,
    response: Response,
    db=Depends(get_db),
):
    """Accepts either JSON `{email, password, remember_me}` or an OAuth2 form
    (username/password fields) so Swagger's Authorize button works too."""
    creds = None
    content_type = request.headers.get("content-type", "").lower()
    if "application/json" in content_type:
        try:
            body = await request.json()
        except Exception:
            body = {}
        if isinstance(body, dict) and body.get("email"):
            creds = LoginJSON(**body)
    else:
        try:
            form = await request.form()
            username = form.get("username") or form.get("email")
            if username:
                creds = LoginJSON(
                    email=username,
                    password=form.get("password") or "",
                    remember_me=True,
                )
        except Exception:
            creds = None
    if creds is None:
        raise HTTPException(status_code=422, detail="Provide JSON {email, password} or OAuth2 form credentials.")

    user = await db.users.find_one({"email": creds.email.lower()})
    if not user or not verify_password(creds.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = _issue(response, str(user["_id"]), remember=creds.remember_me)
    return ok({"token": token, "user": user_to_dict(user)})


@router.post("/logout", description="Stateless JWT logout; clears the auth cookie.")
async def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return ok({"message": "Logged out."})


@router.get("/me", description="Current authenticated user (hydrates the frontend).")
async def me(user=Depends(get_current_user)):
    return ok({"user": user_to_dict(user)})


@users_router.put("/me", description="Update profile fields (name, company).")
async def update_me(payload: UpdateProfileRequest, user=Depends(get_current_user), db=Depends(get_db)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if updates:
        await db.users.update_one({"_id": user["_id"]}, {"$set": updates})
    refreshed = await db.users.find_one({"_id": user["_id"]})
    return ok({"user": user_to_dict(refreshed)})


@router.post("/forgot-password", description="Issue a password reset token (returned in dev; no mailer).")
async def forgot_password(payload: ForgotPasswordRequest, db=Depends(get_db)):
    import secrets

    user = await db.users.find_one({"email": payload.email.lower()})
    if not user:
        # Do not reveal whether the email exists.
        return ok({"message": "If an account matches, a reset link has been sent."})
    token = secrets.token_urlsafe(32)
    from datetime import datetime, timedelta, timezone

    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {
            "reset_token_hash": hash_password(token),
            "reset_token_expires": datetime.now(timezone.utc) + timedelta(minutes=30),
        }},
    )
    return ok({
        "message": "If an account matches, a reset link has been sent.",
        "reset_token": token,  # dev convenience; remove when a mailer is wired
    })


@router.post("/reset-password", description="Reset password using the token from forgot-password.")
async def reset_password(payload: ResetPasswordRequest, db=Depends(get_db)):
    from datetime import datetime, timezone

    user = await db.users.find_one({"reset_token_expires": {"$gt": datetime.now(timezone.utc)}})
    while user:
        if verify_password(payload.token, user.get("reset_token_hash", "")):
            break
        user = None
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token.")
    await db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password)},
         "$unset": {"reset_token_hash": "", "reset_token_expires": ""}},
    )
    return ok({"message": "Password updated successfully."})
