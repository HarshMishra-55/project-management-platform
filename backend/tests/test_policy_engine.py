import pytest

from app.authz.engine import PolicyEngine, authorize
from app.core.exceptions import ForbiddenError
from app.models.project import Project, ProjectMember
from app.models.task import Task
from app.models.user import User


def _project(owner_id=1, members=(1,)):
    p = Project(id=1, name="P", owner_id=owner_id)
    p.memberships = [ProjectMember(project_id=1, user_id=u) for u in members]
    return p


def test_unknown_predicate_fails_fast():
    with pytest.raises(ValueError):
        PolicyEngine({"policies": {"x:y": {"rule": {"predicate": "does_not_exist"}}}})


def test_default_deny_for_unknown_action():
    engine = PolicyEngine({"policies": {}})
    assert engine.evaluate(User(id=1, is_active=True), "anything", None).allowed is False


def test_all_any_not_composition():
    engine = PolicyEngine(
        {
            "policies": {
                "a": {
                    "rule": {
                        "all": [
                            {"predicate": "is_project_member"},
                            {"not": {"predicate": "is_project_owner"}},
                        ]
                    }
                }
            }
        }
    )
    project = _project(owner_id=1, members=(1, 2))
    assert engine.evaluate(User(id=2, is_active=True), "a", project).allowed
    assert not engine.evaluate(User(id=1, is_active=True), "a", project).allowed


def test_authorize_raises_with_policy_description():
    task = Task(id=1, status="in_progress", creator_id=1, project=_project())
    with pytest.raises(ForbiddenError) as exc:
        authorize(User(id=1, is_active=True), "task:delete", task)
    assert "Todo" in exc.value.message
