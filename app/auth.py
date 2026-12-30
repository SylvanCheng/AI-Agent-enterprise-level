"""Login and JWT. Demo only: in a company this is Entra ID or another identity provider, not our own passwords."""
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings
from app.users import USERS, User

DEMO_PASSWORD = "demo"
bearer = HTTPBearer()


def create_token(name: str, password: str) -> str:
    if name not in USERS or password != DEMO_PASSWORD:
        raise HTTPException(401, "wrong name or password")
    payload = {"sub": name, "exp": datetime.now(UTC) + timedelta(hours=1)}  # short life: hard to revoke a JWT
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def current_user(credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> User:
    """Every protected endpoint depends on this. Role and groups come from the server, not from the client."""
    try:
        payload = jwt.decode(credentials.credentials, settings.jwt_secret, algorithms=["HS256"])
        return USERS[payload["sub"]]
    except (jwt.InvalidTokenError, KeyError) as error:
        raise HTTPException(401, "invalid or expired token") from error


CurrentUser = Annotated[User, Depends(current_user)]
