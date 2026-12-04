from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.models import DeviceAnalyticsResponse
from app.repositories.analytics_repository import SQLAlchemyAnalyticsRepository

router = APIRouter(prefix="/analytics", tags=["analytics"])
SessionDependency = Annotated[Session, Depends(get_session)]


@router.get("/devices", response_model=DeviceAnalyticsResponse)
def get_device_analytics(session: SessionDependency) -> DeviceAnalyticsResponse:
    return SQLAlchemyAnalyticsRepository(session).get_device_analytics()
