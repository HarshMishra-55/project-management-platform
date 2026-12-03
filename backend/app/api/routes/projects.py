from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbSession
from app.models.enums import ProjectStatus
from app.schemas.common import Page
from app.schemas.project import AddMemberRequest, ProjectCreate, ProjectOut, ProjectUpdate
from app.services import project_service

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, db: DbSession, user: CurrentUser):
    return project_service.create_project(db, user, data)


@router.get("", response_model=Page[ProjectOut])
def list_projects(
    db: DbSession,
    user: CurrentUser,
    search: Annotated[str | None, Query(max_length=100)] = None,
    status: ProjectStatus | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 12,
):
    items, total = project_service.list_projects(
        db, user, search, status.value if status else None, page, page_size
    )
    return Page.build(items, total, page, page_size)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: DbSession, user: CurrentUser):
    return project_service.get_project(db, user, project_id)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, data: ProjectUpdate, db: DbSession, user: CurrentUser):
    return project_service.update_project(db, user, project_id, data)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, db: DbSession, user: CurrentUser):
    project_service.delete_project(db, user, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{project_id}/members", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def add_member(project_id: int, data: AddMemberRequest, db: DbSession, user: CurrentUser):
    return project_service.add_member(db, user, project_id, data.email)


@router.delete("/{project_id}/members/{member_id}", response_model=ProjectOut)
def remove_member(project_id: int, member_id: int, db: DbSession, user: CurrentUser):
    return project_service.remove_member(db, user, project_id, member_id)
