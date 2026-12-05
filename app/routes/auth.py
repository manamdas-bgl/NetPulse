from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db.database import SessionDependency
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import (
    create_access_token,
    verify_password,
    verify_password_for_unknown_user,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: SessionDependency) -> TokenResponse:
    user = session.query(UserRow).filter(UserRow.username == payload.username).first()
    if user is None:
        verify_password_for_unknown_user(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    valid = user.is_active and verify_password(payload.password, user.hashed_password)
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return TokenResponse(
        access_token=create_access_token(user.username, user.role),
        token_type="bearer",
    )


@router.get("/me", response_model=UserResponse)
def me(user: Annotated[UserRow, Depends(get_current_user)]) -> UserResponse:
    return UserResponse.model_validate(user, from_attributes=True)
