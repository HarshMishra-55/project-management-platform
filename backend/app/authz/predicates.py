"""Attribute predicates that policies are built from.

Each predicate has the signature (user, resource, **args) -> bool and is registered
under a name so policies in JSON can reference it. Predicates must be side-effect free.
"""
from typing import Callable

from app.models.project import Project
from app.models.task import Task
from app.models.user import User

Predicate = Callable[..., bool]
REGISTRY: dict[str, Predicate] = {}


def predicate(name: str):
    def decorator(fn: Predicate) -> Predicate:
        REGISTRY[name] = fn
        return fn

    return decorator


def _project_of(resource) -> Project | None:
    if isinstance(resource, Project):
        return resource
    if isinstance(resource, Task):
        return resource.project
    return None


@predicate("authenticated")
def authenticated(user: User, resource, **_) -> bool:
    return user is not None and user.is_active


@predicate("is_project_member")
def is_project_member(user: User, resource, **_) -> bool:
    project = _project_of(resource)
    return project is not None and user.id in project.member_ids


@predicate("is_project_owner")
def is_project_owner(user: User, resource, **_) -> bool:
    project = _project_of(resource)
    return project is not None and project.owner_id == user.id


@predicate("is_task_creator")
def is_task_creator(user: User, resource, **_) -> bool:
    return isinstance(resource, Task) and resource.creator_id == user.id


@predicate("is_task_assignee")
def is_task_assignee(user: User, resource, **_) -> bool:
    return isinstance(resource, Task) and resource.assignee_id == user.id


@predicate("task_status_is")
def task_status_is(user: User, resource, status: str = "", **_) -> bool:
    return isinstance(resource, Task) and resource.status == status


@predicate("task_has_assignee")
def task_has_assignee(user: User, resource, **_) -> bool:
    return isinstance(resource, Task) and resource.assignee_id is not None


@predicate("task_info_complete")
def task_info_complete(user: User, resource, **_) -> bool:
    """Required info for completion: title, description, priority and due date."""
    if not isinstance(resource, Task):
        return False
    return bool(
        resource.title
        and resource.title.strip()
        and resource.description
        and resource.description.strip()
        and resource.priority
        and resource.due_date
    )
