from datetime import datetime, timezone

from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession, TokenPayload
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: DbSession):
    return auth_service.register_user(db, data)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: DbSession):
    user = auth_service.authenticate(db, data.email, data.password)
    token, expires_in = auth_service.issue_token(user)
    return TokenResponse(access_token=token, expires_in=expires_in, user=user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(db: DbSession, payload: TokenPayload, _: CurrentUser):
    """Revokes the presented token so it can no longer be used."""
    auth_service.revoke_token(db, payload["jti"], datetime.fromtimestamp(payload["exp"], tz=timezone.utc))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user
