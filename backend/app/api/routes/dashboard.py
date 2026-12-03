from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.task import DashboardStats
from app.services import task_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats", response_model=DashboardStats)
def stats(db: DbSession, user: CurrentUser):
    return task_service.dashboard_stats(db, user)
