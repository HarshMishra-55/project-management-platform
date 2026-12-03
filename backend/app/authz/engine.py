"""Centralized Policy-Based Access Control (PBAC).

All authorization decisions go through `authorize(user, action, resource)`.
Policies live in policies.json (configurable, not hardcoded); this module only
evaluates them. Services call `authorize` and never contain permission logic.

Rule grammar (JSON):
    {"predicate": "name", "args": {...}}   -> leaf, calls a registered predicate
    {"all": [rule, ...]}                   -> every sub-rule must pass
    {"any": [rule, ...]}                   -> at least one sub-rule must pass
    {"not": rule}                          -> negation
Anything not covered by a policy is denied (default deny).
"""
import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.authz.predicates import REGISTRY
from app.core.config import get_settings
from app.core.exceptions import ForbiddenError

logger = logging.getLogger(__name__)
DEFAULT_POLICY_FILE = Path(__file__).with_name("policies.json")


@dataclass(frozen=True)
class Decision:
    allowed: bool
    action: str
    reason: str


class PolicyEngine:
    def __init__(self, policy_document: dict):
        self.policies: dict[str, dict] = policy_document.get("policies", {})
        self._validate()

    @classmethod
    def from_file(cls, path: Path) -> "PolicyEngine":
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh))

    def _validate(self) -> None:
        """Fail fast at startup if a policy references an unknown predicate."""

        def walk(rule: dict, action: str) -> None:
            if "predicate" in rule:
                if rule["predicate"] not in REGISTRY:
                    raise ValueError(f"Policy '{action}' uses unknown predicate '{rule['predicate']}'")
            elif "all" in rule or "any" in rule:
                for sub in rule.get("all", []) + rule.get("any", []):
                    walk(sub, action)
            elif "not" in rule:
                walk(rule["not"], action)
            else:
                raise ValueError(f"Policy '{action}' has an invalid rule: {rule}")

        for action, policy in self.policies.items():
            walk(policy["rule"], action)

    def _eval(self, rule: dict, user, resource) -> bool:
        if "predicate" in rule:
            return REGISTRY[rule["predicate"]](user, resource, **rule.get("args", {}))
        if "all" in rule:
            return all(self._eval(r, user, resource) for r in rule["all"])
        if "any" in rule:
            return any(self._eval(r, user, resource) for r in rule["any"])
        return not self._eval(rule["not"], user, resource)

    def evaluate(self, user, action: str, resource=None) -> Decision:
        policy = self.policies.get(action)
        if policy is None:
            return Decision(False, action, f"No policy defined for '{action}' (default deny)")
        allowed = self._eval(policy["rule"], user, resource)
        reason = "Allowed" if allowed else policy.get("description", "Denied by policy")
        return Decision(allowed, action, reason)


@lru_cache
def get_engine() -> PolicyEngine:
    path = Path(get_settings().policy_file) if get_settings().policy_file else DEFAULT_POLICY_FILE
    return PolicyEngine.from_file(path)


def is_allowed(user, action: str, resource=None) -> bool:
    return get_engine().evaluate(user, action, resource).allowed


def authorize(user, action: str, resource=None) -> None:
    """Raises ForbiddenError unless the policy for `action` allows `user` on `resource`."""
    decision = get_engine().evaluate(user, action, resource)
    if not decision.allowed:
        logger.info("PBAC deny: user=%s action=%s", getattr(user, "id", None), action)
        raise ForbiddenError(decision.reason, details={"action": action})
