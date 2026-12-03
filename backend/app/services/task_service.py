import logging
from datetime import date, datetime, timezone

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.authz.engine import authorize
from app.core.exceptions import AppError, NotFoundError
from app.models.enums import TaskPriority, TaskStatus
from app.models.project import Project, ProjectMember
from app.models.task import Task
from app.models.user import User
from app.schemas.task import TaskCreate, TaskUpdate
from app.services import project_service

logger = logging.getLogger(__name__)

SORTABLE = {
    "created_at": Task.created_at,
    "updated_at": Task.updated_at,
    "due_date": Task.due_date,
    "title": Task.title,
    "priority": case({"high": 3, "medium": 2, "low": 1}, value=Task.priority, else_=0),
}


def _enum_value(v):
    return v.value if hasattr(v, "value") else v


def _task_query():
    return select(Task).options(
        joinedload(Task.creator), joinedload(Task.assignee), joinedload(Task.project).joinedload(Project.memberships)
    )


def _get_or_404(db: Session, task_id: int) -> Task:
    task = db.scalars(_task_query().where(Task.id == task_id)).unique().first()
    if not task:
        raise NotFoundError("Task not found")
    return task


def _validate_assignee(project: Project, assignee_id: int | None) -> None:
    if assignee_id is not None and assignee_id not in project.member_ids:
        raise AppError("Assignee must be a member of the project", details={"field": "assignee_id"})


def create_task(db: Session, user: User, project_id: int, data: TaskCreate) -> Task:
    project = project_service._get_or_404(db, project_id)
    authorize(user, "task:create", project)
    _validate_assignee(project, data.assignee_id)

    task = Task(
        project=project,
        creator_id=user.id,
        title=data.title,
        description=data.description,
        status=data.status.value,
        priority=data.priority.value,
        due_date=data.due_date,
        assignee_id=data.assignee_id,
    )
    if task.status == TaskStatus.COMPLETED.value:
        authorize(user, "task:complete", task)
        task.completed_at = datetime.now(timezone.utc)
    db.add(task)
    db.commit()
    logger.info("Task created: id=%s project=%s by=%s", task.id, project_id, user.id)
    return _get_or_404(db, task.id)


def list_tasks(
    db: Session,
    user: User,
    project_id: int,
    *,
    search: str | None,
    status: TaskStatus | None,
    priority: TaskPriority | None,
    assignee_id: int | None,
    sort_by: str,
    order: str,
    page: int,
    page_size: int,
) -> tuple[list[Task], int]:
    project = project_service._get_or_404(db, project_id)
    authorize(user, "task:view", project)

    stmt = _task_query().where(Task.project_id == project_id)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(Task.title.ilike(like), Task.description.ilike(like)))
    if status:
        stmt = stmt.where(Task.status == status.value)
    if priority:
        stmt = stmt.where(Task.priority == priority.value)
    if assignee_id:
        stmt = stmt.where(Task.assignee_id == assignee_id)

    total = db.scalar(select(func.count()).select_from(stmt.with_only_columns(Task.id).order_by(None).subquery())) or 0
    column = SORTABLE.get(sort_by, Task.created_at)
    ordering = column.asc() if order == "asc" else column.desc()
    rows = (
        db.scalars(stmt.order_by(ordering, Task.id.desc()).offset((page - 1) * page_size).limit(page_size))
        .unique()
        .all()
    )
    return list(rows), total


def get_task(db: Session, user: User, task_id: int) -> Task:
    task = _get_or_404(db, task_id)
    authorize(user, "task:view", task)
    return task


def update_task(db: Session, user: User, task_id: int, data: TaskUpdate) -> Task:
    task = _get_or_404(db, task_id)
    authorize(user, "task:update", task)

    changes = data.model_dump(exclude_unset=True)
    for non_nullable in ("title", "status", "priority"):
        if non_nullable in changes and changes[non_nullable] is None:
            raise AppError(f"{non_nullable} cannot be null", details={"field": non_nullable})
    if "assignee_id" in changes:
        _validate_assignee(task.project, changes["assignee_id"])

    previous_status = task.status
    for field, value in changes.items():
        setattr(task, field, _enum_value(value))

    # Completion is a separate policy, evaluated against the task *as it would be saved*.
    # Raising here aborts the request; the session is rolled back, so nothing is persisted.
    if task.status == TaskStatus.COMPLETED.value and previous_status != TaskStatus.COMPLETED.value:
        authorize(user, "task:complete", task)
        task.completed_at = datetime.now(timezone.utc)
    elif task.status != TaskStatus.COMPLETED.value:
        task.completed_at = None
    elif previous_status == TaskStatus.COMPLETED.value:
        # Editing an already-completed task must keep it valid (e.g. can't unassign it)
        authorize(user, "task:complete", task)

    db.commit()
    return _get_or_404(db, task_id)


def delete_task(db: Session, user: User, task_id: int) -> None:
    task = _get_or_404(db, task_id)
    authorize(user, "task:delete", task)
    db.delete(task)
    db.commit()
    logger.info("Task deleted: id=%s by=%s", task_id, user.id)


def dashboard_stats(db: Session, user: User) -> dict:
    member_projects = select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)

    total_projects = db.scalar(select(func.count()).select_from(Project).where(Project.id.in_(member_projects))) or 0
    active_projects = (
        db.scalar(
            select(func.count()).select_from(Project).where(Project.id.in_(member_projects), Project.status == "active")
        )
        or 0
    )
    by_status = dict(
        db.execute(
            select(Task.status, func.count()).where(Task.project_id.in_(member_projects)).group_by(Task.status)
        ).all()
    )
    overdue = (
        db.scalar(
            select(func.count())
            .select_from(Task)
            .where(Task.project_id.in_(member_projects), Task.status != "completed", Task.due_date < date.today())
        )
        or 0
    )
    assigned = (
        db.scalar(
            select(func.count())
            .select_from(Task)
            .where(Task.project_id.in_(member_projects), Task.assignee_id == user.id, Task.status != "completed")
        )
        or 0
    )
    todo, in_progress, completed = (by_status.get(s, 0) for s in ("todo", "in_progress", "completed"))
    return {
        "total_projects": total_projects,
        "active_projects": active_projects,
        "total_tasks": todo + in_progress + completed,
        "completed_tasks": completed,
        "pending_tasks": todo + in_progress,
        "todo_tasks": todo,
        "in_progress_tasks": in_progress,
        "overdue_tasks": overdue,
        "assigned_to_me": assigned,
    }
