from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.models import DeviceAnalyticsResponse
from app.repositories.analytics_repository import SQLAlchemyAnalyticsRepository
from app.auth import get_current_user
from app.db.models import UserRow

router = APIRouter(prefix="/analytics", tags=["analytics"])
SessionDependency = Annotated[Session, Depends(get_session)]


@router.get("/devices", response_model=DeviceAnalyticsResponse)
def get_device_analytics(
    session: SessionDependency,
    _user: Annotated[UserRow, Depends(get_current_user)],
) -> DeviceAnalyticsResponse:
    return SQLAlchemyAnalyticsRepository(session).get_device_analytics()
