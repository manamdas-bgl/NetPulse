from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import SessionDependency
from app.db.models import UserRow
from app.security import decode_access_token


async def get_current_user(
    session: SessionDependency,
    authorization: str | None = Header(default=None),
) -> UserRow:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not authorization or not authorization.startswith("Bearer "):
        raise unauthorized

    token = authorization[7:].strip()
    if not token:
        raise unauthorized

    try:
        payload = decode_access_token(token)
        username = payload.get("sub")
    except Exception:
        raise unauthorized

    if not isinstance(username, str):
        raise unauthorized

    user = session.query(UserRow).filter(UserRow.username == username).first()
    if user is None or not user.is_active:
        raise unauthorized
    return user


def require_admin(user: Annotated[UserRow, Depends(get_current_user)]) -> UserRow:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin permission required",
        )
    return user
