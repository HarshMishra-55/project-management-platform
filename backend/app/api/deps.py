from typing import Annotated, Iterator

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.models.user import User
from app.services import auth_service

bearer_scheme = HTTPBearer(auto_error=False, description="Paste the access_token from /auth/login")


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def get_token_payload(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> dict:
    if credentials is None:
        raise UnauthorizedError("Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise UnauthorizedError("Token has expired")
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid token")
    if auth_service.is_token_revoked(db, payload["jti"]):
        raise UnauthorizedError("Token has been revoked")
    return payload


TokenPayload = Annotated[dict, Depends(get_token_payload)]


def get_current_user(db: DbSession, payload: TokenPayload) -> User:
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise UnauthorizedError("User no longer exists or is inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
