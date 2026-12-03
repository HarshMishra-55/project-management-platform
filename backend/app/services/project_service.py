import logging

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.authz.engine import authorize
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models.project import Project, ProjectMember
from app.models.task import Task
from app.models.user import User
from app.schemas.project import ProjectCreate, ProjectUpdate

logger = logging.getLogger(__name__)


def _load_options():
    return (selectinload(Project.memberships).selectinload(ProjectMember.user),)


def _get_or_404(db: Session, project_id: int) -> Project:
    project = db.scalar(select(Project).where(Project.id == project_id).options(*_load_options()))
    if not project:
        raise NotFoundError("Project not found")
    return project


def get_project(db: Session, user: User, project_id: int) -> Project:
    """Loads a project and enforces the `project:view` policy."""
    project = _get_or_404(db, project_id)
    authorize(user, "project:view", project)
    return project


def get_project_for_action(db: Session, user: User, project_id: int, action: str) -> Project:
    project = _get_or_404(db, project_id)
    authorize(user, action, project)
    return project


def create_project(db: Session, user: User, data: ProjectCreate) -> Project:
    authorize(user, "project:create")
    project = Project(name=data.name, description=data.description, owner_id=user.id)
    project.memberships.append(ProjectMember(user_id=user.id))  # owner is always a member
    db.add(project)
    db.commit()
    logger.info("Project created: id=%s owner=%s", project.id, user.id)
    return _get_or_404(db, project.id)


def list_projects(
    db: Session, user: User, search: str | None, status: str | None, page: int, page_size: int
) -> tuple[list[Project], int]:
    # List endpoints scope the query to memberships, which is the SQL form of the
    # `project:view` policy (a project is visible iff the user is a member).
    stmt = (
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(ProjectMember.user_id == user.id)
    )
    if search:
        stmt = stmt.where(Project.name.ilike(f"%{search}%"))
    if status:
        stmt = stmt.where(Project.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(*_load_options())
        .order_by(Project.created_at.desc(), Project.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(rows), total


def update_project(db: Session, user: User, project_id: int, data: ProjectUpdate) -> Project:
    project = get_project_for_action(db, user, project_id, "project:update")
    changes = data.model_dump(exclude_unset=True)
    if "name" in changes and changes["name"] is None:
        raise AppError("name cannot be null")
    if "status" in changes and changes["status"] is None:
        raise AppError("status cannot be null")
    for field, value in changes.items():
        setattr(project, field, value.value if hasattr(value, "value") else value)
    db.commit()
    return _get_or_404(db, project_id)


def delete_project(db: Session, user: User, project_id: int) -> None:
    project = get_project_for_action(db, user, project_id, "project:delete")
    db.delete(project)
    db.commit()
    logger.info("Project deleted: id=%s by=%s", project_id, user.id)


def add_member(db: Session, user: User, project_id: int, email: str) -> Project:
    project = get_project_for_action(db, user, project_id, "project:manage_members")
    new_member = db.scalar(select(User).where(User.email == email.lower()))
    if not new_member:
        raise NotFoundError("No registered user with that email")
    if new_member.id in project.member_ids:
        raise ConflictError("User is already a member of this project")
    db.add(ProjectMember(project_id=project.id, user_id=new_member.id))
    db.commit()
    return _get_or_404(db, project_id)


def remove_member(db: Session, user: User, project_id: int, member_id: int) -> Project:
    project = get_project_for_action(db, user, project_id, "project:manage_members")
    if member_id == project.owner_id:
        raise AppError("The project owner cannot be removed from the project")
    membership = db.get(ProjectMember, (project.id, member_id))
    if not membership:
        raise NotFoundError("User is not a member of this project")
    # Unassign the removed member's tasks so no task points at a non-member
    db.execute(
        update(Task).where(Task.project_id == project.id, Task.assignee_id == member_id).values(assignee_id=None)
    )
    db.delete(membership)
    db.commit()
    return _get_or_404(db, project_id)
