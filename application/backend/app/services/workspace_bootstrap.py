"""Migration et création initiale des workspaces."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Platform, User, Workspace, WorkspaceMember


async def ensure_user_workspace(db: AsyncSession, user: User) -> Workspace:
    """Crée workspace + membership owner si l'utilisateur n'en a pas."""
    existing = await db.execute(
        select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)
    )
    membership = existing.scalar_one_or_none()
    if membership is not None:
        ws = await db.get(Workspace, membership.workspace_id)
        if ws is not None:
            return ws

    name = (user.organization_name or user.full_name or "Mon organisation").strip()
    workspace = Workspace(name=name[:255], created_by_id=user.id)
    db.add(workspace)
    await db.flush()

    db.add(
        WorkspaceMember(
            workspace_id=workspace.id,
            user_id=user.id,
            role="owner",
        )
    )

    platforms = (
        await db.execute(select(Platform).where(Platform.owner_id == user.id))
    ).scalars().all()
    for platform in platforms:
        if platform.workspace_id is None:
            platform.workspace_id = workspace.id

    await db.commit()
    await db.refresh(workspace)
    return workspace


async def migrate_legacy_workspaces(db: AsyncSession) -> dict[str, int]:
    """Assure un workspace pour chaque utilisateur et lie les plateformes."""
    users = (await db.execute(select(User))).scalars().all()
    created = 0
    linked = 0

    for user in users:
        member = (
            await db.execute(
                select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)
            )
        ).scalar_one_or_none()

        workspace_id: int | None = None
        if member is None:
            name = (user.organization_name or user.full_name or "Mon organisation").strip()
            workspace = Workspace(name=name[:255], created_by_id=user.id)
            db.add(workspace)
            await db.flush()
            db.add(
                WorkspaceMember(
                    workspace_id=workspace.id,
                    user_id=user.id,
                    role="owner",
                )
            )
            workspace_id = workspace.id
            created += 1
        else:
            workspace_id = member.workspace_id

        platforms = (
            await db.execute(
                select(Platform).where(
                    Platform.owner_id == user.id,
                    Platform.workspace_id.is_(None),
                )
            )
        ).scalars().all()
        for platform in platforms:
            platform.workspace_id = workspace_id
            linked += 1

    await db.commit()
    return {"workspaces_created": created, "platforms_linked": linked}
