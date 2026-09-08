"""Rôles et permissions des espaces de travail (workspace)."""

from __future__ import annotations

WORKSPACE_ROLES = ("owner", "admin", "auditor", "reader")

ROLE_LABELS: dict[str, str] = {
    "owner": "Propriétaire",
    "admin": "Administrateur",
    "auditor": "Auditeur",
    "reader": "Lecteur",
}

PERMISSION_VIEW_REPORTS = "view_reports"
PERMISSION_LAUNCH_AUDIT = "launch_audit"
PERMISSION_MANAGE_PLATFORMS = "manage_platforms"
PERMISSION_MANAGE_CI = "manage_ci"
PERMISSION_MANAGE_MONITORING = "manage_monitoring"
PERMISSION_MANAGE_MEMBERS = "manage_members"
PERMISSION_MANAGE_WORKSPACE = "manage_workspace"

ALL_PERMISSIONS: frozenset[str] = frozenset(
    {
        PERMISSION_VIEW_REPORTS,
        PERMISSION_LAUNCH_AUDIT,
        PERMISSION_MANAGE_PLATFORMS,
        PERMISSION_MANAGE_CI,
        PERMISSION_MANAGE_MONITORING,
        PERMISSION_MANAGE_MEMBERS,
        PERMISSION_MANAGE_WORKSPACE,
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "owner": ALL_PERMISSIONS,
    "admin": frozenset(
        {
            PERMISSION_VIEW_REPORTS,
            PERMISSION_LAUNCH_AUDIT,
            PERMISSION_MANAGE_PLATFORMS,
            PERMISSION_MANAGE_CI,
            PERMISSION_MANAGE_MONITORING,
            PERMISSION_MANAGE_MEMBERS,
            PERMISSION_MANAGE_WORKSPACE,
        }
    ),
    "auditor": frozenset({PERMISSION_VIEW_REPORTS, PERMISSION_LAUNCH_AUDIT}),
    "reader": frozenset({PERMISSION_VIEW_REPORTS}),
}

ASSIGNABLE_ROLES: dict[str, frozenset[str]] = {
    "owner": frozenset(WORKSPACE_ROLES),
    "admin": frozenset({"admin", "auditor", "reader"}),
    "auditor": frozenset(),
    "reader": frozenset(),
}


def role_has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def permissions_for_role(role: str) -> list[str]:
    perms = ROLE_PERMISSIONS.get(role, frozenset())
    return sorted(perms)
