"""Role-based permission matrix for destructive and sensitive operations."""
from typing import FrozenSet

# Wildcard * means all permissions. e.g. "write:clinics", "read:analytics"
ROLE_PERMISSIONS: dict[str, FrozenSet[str]] = {
    "owner": frozenset({"*"}),
    "admin": frozenset({"*"}),
    "senior_admin": frozenset({
        "read:*",
        "write:appointments",
        "write:clients",
        "read:analytics",
        "write:conversations",
    }),
    "doctor": frozenset({
        "read:own_schedule",
        "write:own_appointments",
        "read:own_clients",
        "read:appointments",
    }),
    "superadmin": frozenset({"*"}),
}


def has_permission(role: str | None, required: str) -> bool:
    if not role:
        return False
    perms = ROLE_PERMISSIONS.get(role, frozenset())
    if "*" in perms:
        return True
    if required in perms:
        return True
    if required.startswith("read:") and "read:*" in perms:
        return True
    if required.startswith("write:") and "write:*" in perms:
        return True
    return False


def require_permission(*allowed: str):
    """Dependency: require user to have at least one of the given permissions."""
    from typing import Annotated
    from fastapi import Depends
    from .deps import get_current_user_role
    from .exceptions import ForbiddenError

    async def _require(user_role: Annotated[str | None, Depends(get_current_user_role)]) -> str:
        if not user_role:
            raise ForbiddenError("Role required")
        for perm in allowed:
            if has_permission(user_role, perm):
                return user_role
        raise ForbiddenError(f"Required permission: one of {list(allowed)}")

    return _require
