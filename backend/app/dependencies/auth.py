"""Authentication dependencies: OAuth2 bearer + role enforcement."""
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer

from app.config.database import get_db
from app.utils.security import decode_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def _resolve_user(request: Request, token: str = None):
    """Resolve the current user from bearer token or cookie."""
    if not token:
        token = request.cookies.get("resumeiq_token")
    if not token:
        return None
    payload = decode_token(token)
    if not payload or not payload.get("sub"):
        return None
    db = get_db()
    from bson import ObjectId

    try:
        user = await db.users.find_one({"_id": ObjectId(payload["sub"])})
    except Exception:
        return None
    return user


async def get_current_user(request: Request, token: str = Depends(oauth2_scheme)):
    user = await _resolve_user(request, token)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


async def get_current_user_optional(request: Request, token: str = Depends(oauth2_scheme)):
    return await _resolve_user(request, token)


def require_role(*roles: str):
    """Dependency factory enforcing user roles (e.g. require_role('admin'))."""
    async def checker(user=Depends(get_current_user)):
        if user.get("role") not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return checker


def user_to_dict(user: dict) -> dict:
    """Shape the user document for the frontend (AuthContext user)."""
    name = user.get("name", "")
    return {
        "id": str(user["_id"]),
        "name": name,
        "email": user.get("email", ""),
        "role": user.get("role", "recruiter"),
        "company": user.get("company", ""),
        "initials": "".join(w[0] for w in name.split()[:2]).upper() or "U",
    }
