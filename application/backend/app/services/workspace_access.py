"""Accès aux ressources par workspace et permissions."""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Platform, User, Workspace, WorkspaceMember
from app.workspace_roles import role_has_permission


async def get_user_workspace_ids(db: AsyncSession, user_id: int) -> list[int]:
    result = await db.execute(
        select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user_id)
    )
    return list(result.scalars().all())


def platform_access_filter(user_id: int):
    """Filtre SQL : plateformes accessibles via membership workspace ou legacy owner."""
    workspace_ids = (
        select(WorkspaceMember.workspace_id)
        .where(WorkspaceMember.user_id == user_id)
        .scalar_subquery()
    )
    return or_(Platform.workspace_id.in_(workspace_ids), Platform.owner_id == user_id)


async def get_membership(
    db: AsyncSession, user_id: int, workspace_id: int
) -> WorkspaceMember | None:
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.user_id == user_id,
            WorkspaceMember.workspace_id == workspace_id,
        )
    )
    return result.scalar_one_or_none()


async def require_workspace_permission(
    db: AsyncSession,
    user_id: int,
    workspace_id: int,
    permission: str,
) -> WorkspaceMember:
    membership = await get_membership(db, user_id, workspace_id)
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Espace introuvable")
    if not role_has_permission(membership.role, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission insuffisante pour cette action.",
        )
    return membership


async def user_has_permission(
    db: AsyncSession, user_id: int, workspace_id: int, permission: str
) -> bool:
    membership = await get_membership(db, user_id, workspace_id)
    if membership is None:
        return False
    return role_has_permission(membership.role, permission)


async def get_platform_for_user(
    db: AsyncSession,
    user_id: int,
    platform_id: int,
    permission: str | None = None,
) -> Platform:
    result = await db.execute(
        select(Platform).where(Platform.id == platform_id, platform_access_filter(user_id))
    )
    platform = result.scalar_one_or_none()
    if platform is None:
        raise HTTPException(status_code=404, detail="Plateforme introuvable")

    if permission is None:
        return platform

    if platform.owner_id == user_id:
        return platform

    if platform.workspace_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission insuffisante pour cette action.",
        )

    if not await user_has_permission(db, user_id, platform.workspace_id, permission):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission insuffisante pour cette action.",
        )
    return platform


async def get_primary_workspace(
    db: AsyncSession, user: User
) -> tuple[Workspace, WorkspaceMember] | None:
    """Workspace principal : celui où l'utilisateur est owner, sinon le premier."""
    result = await db.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user.id)
        .order_by(
            (WorkspaceMember.role == "owner").desc(),
            WorkspaceMember.joined_at.asc(),
        )
    )
    row = result.first()
    if row is None:
        return None
    return row[0], row[1]


async def get_user_permissions_in_workspace(
    db: AsyncSession, user_id: int, workspace_id: int
) -> list[str]:
    membership = await get_membership(db, user_id, workspace_id)
    if membership is None:
        return []
    from app.workspace_roles import permissions_for_role

    return permissions_for_role(membership.role)


async def resolve_workspace_for_new_platform(
    db: AsyncSession, user_id: int
) -> Workspace:
    """Workspace cible pour une nouvelle plateforme (membership avec manage_platforms)."""
    result = await db.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(
            (WorkspaceMember.role == "owner").desc(),
            WorkspaceMember.joined_at.asc(),
        )
    )
    for workspace, membership in result.all():
        if role_has_permission(membership.role, "manage_platforms"):
            return workspace
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Vous n'avez pas la permission de créer une plateforme.",
    )
