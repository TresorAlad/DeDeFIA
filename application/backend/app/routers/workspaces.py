"""API espaces de travail, membres et invitations."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.auth import get_current_user, get_current_user_id
from app.db import get_db, get_db_ro
from app.models import User, Workspace, WorkspaceInvite, WorkspaceMember
from app.schemas import (
    InviteAcceptOut,
    InviteCreate,
    InviteOut,
    InvitePreviewOut,
    MemberOut,
    MemberRoleUpdate,
    WorkspaceMemberCreate,
    WorkspaceOut,
    WorkspaceUpdate,
)
from app.services.workspace_access import (
    get_membership,
    get_primary_workspace,
    get_user_permissions_in_workspace,
    require_workspace_permission,
)
from app.services.workspace_bootstrap import ensure_user_workspace
from app.workspace_roles import (
    ASSIGNABLE_ROLES,
    PERMISSION_MANAGE_MEMBERS,
    PERMISSION_MANAGE_WORKSPACE,
    ROLE_LABELS,
    WORKSPACE_ROLES,
)

router = APIRouter(tags=["workspaces"])

INVITE_TTL_DAYS = 7


def _member_out(member: WorkspaceMember) -> MemberOut:
    user = member.user
    return MemberOut(
        user_id=member.user_id,
        full_name=user.full_name if user else "",
        email=user.email if user else "",
        role=member.role,
        role_label=ROLE_LABELS.get(member.role, member.role),
        joined_at=member.joined_at,
    )


def _workspace_out(
    workspace: Workspace,
    membership: WorkspaceMember,
    permissions: list[str],
) -> WorkspaceOut:
    return WorkspaceOut(
        id=workspace.id,
        name=workspace.name,
        role=membership.role,
        role_label=ROLE_LABELS.get(membership.role, membership.role),
        permissions=permissions,
        created_at=workspace.created_at,
    )


def _invite_out(invite: WorkspaceInvite, invited_by: User | None = None) -> InviteOut:
    return InviteOut(
        id=invite.id,
        email=invite.email,
        role=invite.role,
        role_label=ROLE_LABELS.get(invite.role, invite.role),
        token=invite.token,
        expires_at=invite.expires_at,
        accepted_at=invite.accepted_at,
        invited_by_name=invited_by.full_name if invited_by else None,
        created_at=invite.created_at,
    )


@router.get("/workspaces", response_model=list[WorkspaceOut])
async def list_workspaces(
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(
        select(Workspace, WorkspaceMember)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == user_id)
        .order_by(Workspace.name.asc())
    )
    out: list[WorkspaceOut] = []
    for workspace, membership in result.all():
        perms = await get_user_permissions_in_workspace(db, user_id, workspace.id)
        out.append(_workspace_out(workspace, membership, perms))
    return out


@router.get("/workspaces/current", response_model=WorkspaceOut)
async def get_current_workspace(
    db: AsyncSession = Depends(get_db_ro),
    user: User = Depends(get_current_user),
):
    pair = await get_primary_workspace(db, user)
    if pair is None:
        workspace = await ensure_user_workspace(db, user)
        membership = await get_membership(db, user.id, workspace.id)
        if membership is None:
            raise HTTPException(status_code=404, detail="Espace introuvable")
        pair = (workspace, membership)
    workspace, membership = pair
    perms = await get_user_permissions_in_workspace(db, user.id, workspace.id)
    return _workspace_out(workspace, membership, perms)


@router.patch("/workspaces/{workspace_id}", response_model=WorkspaceOut)
async def update_workspace(
    workspace_id: int,
    payload: WorkspaceUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    membership = await require_workspace_permission(
        db, user_id, workspace_id, PERMISSION_MANAGE_WORKSPACE
    )
    workspace = await db.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(status_code=404, detail="Espace introuvable")
    workspace.name = payload.name.strip()
    await db.commit()
    await db.refresh(workspace)
    perms = await get_user_permissions_in_workspace(db, user_id, workspace_id)
    return _workspace_out(workspace, membership, perms)


@router.get("/workspaces/{workspace_id}/members", response_model=list[MemberOut])
async def list_members(
    workspace_id: int,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    await require_workspace_permission(db, user_id, workspace_id, PERMISSION_MANAGE_MEMBERS)
    result = await db.execute(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(WorkspaceMember.workspace_id == workspace_id)
        .order_by(WorkspaceMember.joined_at.asc())
    )
    return [_member_out(m) for m in result.scalars().all()]


@router.post(
    "/workspaces/{workspace_id}/members",
    response_model=MemberOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_member_by_email(
    workspace_id: int,
    payload: WorkspaceMemberCreate,
    db: AsyncSession = Depends(get_db),
    actor_id: int = Depends(get_current_user_id),
):
    actor_membership = await require_workspace_permission(
        db, actor_id, workspace_id, PERMISSION_MANAGE_MEMBERS
    )
    role = payload.role.strip().lower()
    if role not in WORKSPACE_ROLES:
        raise HTTPException(status_code=400, detail="Rôle invalide.")
    if role not in ASSIGNABLE_ROLES.get(actor_membership.role, frozenset()):
        raise HTTPException(status_code=403, detail="Vous ne pouvez pas attribuer ce rôle.")

    target = (
        await db.execute(select(User).where(User.email == payload.email.strip().lower()))
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=404,
            detail="Utilisateur introuvable. Envoyez une invitation par e-mail.",
        )

    existing = await get_membership(db, target.id, workspace_id)
    if existing is not None:
        raise HTTPException(status_code=400, detail="Cet utilisateur est déjà membre.")

    member = WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=role)
    db.add(member)
    await db.commit()
    await db.refresh(member)
    result = await db.execute(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(WorkspaceMember.id == member.id)
    )
    return _member_out(result.scalar_one())


@router.patch("/workspaces/{workspace_id}/members/{member_user_id}", response_model=MemberOut)
async def update_member_role(
    workspace_id: int,
    member_user_id: int,
    payload: MemberRoleUpdate,
    db: AsyncSession = Depends(get_db),
    actor_id: int = Depends(get_current_user_id),
):
    actor_membership = await require_workspace_permission(
        db, actor_id, workspace_id, PERMISSION_MANAGE_MEMBERS
    )
    role = payload.role.strip().lower()
    if role not in WORKSPACE_ROLES:
        raise HTTPException(status_code=400, detail="Rôle invalide.")
    if role not in ASSIGNABLE_ROLES.get(actor_membership.role, frozenset()):
        raise HTTPException(status_code=403, detail="Vous ne pouvez pas attribuer ce rôle.")

    target = await get_membership(db, member_user_id, workspace_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Membre introuvable.")
    if target.role == "owner" and actor_membership.role != "owner":
        raise HTTPException(status_code=403, detail="Seul le propriétaire peut modifier ce membre.")
    if target.user_id == actor_id and role != target.role:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas modifier votre propre rôle.")

    owners = (
        await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.role == "owner",
            )
        )
    ).scalars().all()
    if target.role == "owner" and role != "owner" and len(owners) <= 1:
        raise HTTPException(status_code=400, detail="L'espace doit conserver au moins un propriétaire.")

    target.role = role
    await db.commit()
    result = await db.execute(
        select(WorkspaceMember)
        .options(joinedload(WorkspaceMember.user))
        .where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == member_user_id,
        )
    )
    return _member_out(result.scalar_one())


@router.delete("/workspaces/{workspace_id}/members/{member_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    workspace_id: int,
    member_user_id: int,
    db: AsyncSession = Depends(get_db),
    actor_id: int = Depends(get_current_user_id),
):
    actor_membership = await require_workspace_permission(
        db, actor_id, workspace_id, PERMISSION_MANAGE_MEMBERS
    )
    target = await get_membership(db, member_user_id, workspace_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Membre introuvable.")
    if target.user_id == actor_id:
        raise HTTPException(status_code=400, detail="Vous ne pouvez pas vous retirer vous-même.")
    if target.role == "owner" and actor_membership.role != "owner":
        raise HTTPException(status_code=403, detail="Seul le propriétaire peut retirer un propriétaire.")
    if target.role == "owner":
        owners = (
            await db.execute(
                select(WorkspaceMember).where(
                    WorkspaceMember.workspace_id == workspace_id,
                    WorkspaceMember.role == "owner",
                )
            )
        ).scalars().all()
        if len(owners) <= 1:
            raise HTTPException(status_code=400, detail="Impossible de retirer le dernier propriétaire.")

    await db.delete(target)
    await db.commit()


@router.get("/workspaces/{workspace_id}/invites", response_model=list[InviteOut])
async def list_invites(
    workspace_id: int,
    db: AsyncSession = Depends(get_db_ro),
    user_id: int = Depends(get_current_user_id),
):
    await require_workspace_permission(db, user_id, workspace_id, PERMISSION_MANAGE_MEMBERS)
    result = await db.execute(
        select(WorkspaceInvite, User)
        .outerjoin(User, User.id == WorkspaceInvite.invited_by_id)
        .where(
            WorkspaceInvite.workspace_id == workspace_id,
            WorkspaceInvite.accepted_at.is_(None),
        )
        .order_by(WorkspaceInvite.created_at.desc())
    )
    return [_invite_out(invite, inviter) for invite, inviter in result.all()]


@router.post(
    "/workspaces/{workspace_id}/invites",
    response_model=InviteOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_invite(
    workspace_id: int,
    payload: InviteCreate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(get_current_user),
):
    actor_membership = await require_workspace_permission(
        db, actor.id, workspace_id, PERMISSION_MANAGE_MEMBERS
    )
    role = payload.role.strip().lower()
    email = payload.email.strip().lower()
    if role not in WORKSPACE_ROLES:
        raise HTTPException(status_code=400, detail="Rôle invalide.")
    if role not in ASSIGNABLE_ROLES.get(actor_membership.role, frozenset()):
        raise HTTPException(status_code=403, detail="Vous ne pouvez pas inviter avec ce rôle.")

    existing_user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing_user is not None:
        member = await get_membership(db, existing_user.id, workspace_id)
        if member is not None:
            raise HTTPException(status_code=400, detail="Cet utilisateur est déjà membre.")

    pending = (
        await db.execute(
            select(WorkspaceInvite).where(
                WorkspaceInvite.workspace_id == workspace_id,
                WorkspaceInvite.email == email,
                WorkspaceInvite.accepted_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if pending is not None and pending.expires_at > datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Une invitation est déjà en attente pour cet e-mail.")

    invite = WorkspaceInvite(
        workspace_id=workspace_id,
        email=email,
        role=role,
        token=secrets.token_urlsafe(32),
        invited_by_id=actor.id,
        expires_at=datetime.now(timezone.utc) + timedelta(days=INVITE_TTL_DAYS),
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return _invite_out(invite, actor)


@router.delete("/workspaces/{workspace_id}/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_invite(
    workspace_id: int,
    invite_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    await require_workspace_permission(db, user_id, workspace_id, PERMISSION_MANAGE_MEMBERS)
    invite = (
        await db.execute(
            select(WorkspaceInvite).where(
                WorkspaceInvite.id == invite_id,
                WorkspaceInvite.workspace_id == workspace_id,
            )
        )
    ).scalar_one_or_none()
    if invite is None:
        raise HTTPException(status_code=404, detail="Invitation introuvable.")
    await db.delete(invite)
    await db.commit()


@router.get("/invites/pending", response_model=list[InviteOut])
async def list_pending_invites_for_me(
    db: AsyncSession = Depends(get_db_ro),
    user: User = Depends(get_current_user),
):
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(WorkspaceInvite, User)
        .outerjoin(User, User.id == WorkspaceInvite.invited_by_id)
        .where(
            WorkspaceInvite.email == user.email.lower(),
            WorkspaceInvite.accepted_at.is_(None),
            WorkspaceInvite.expires_at > now,
        )
        .order_by(WorkspaceInvite.created_at.desc())
    )
    return [_invite_out(invite, inviter) for invite, inviter in result.all()]


@router.get("/invites/{token}", response_model=InvitePreviewOut)
async def preview_invite(
    token: str,
    db: AsyncSession = Depends(get_db_ro),
):
    invite = (
        await db.execute(
            select(WorkspaceInvite)
            .options(joinedload(WorkspaceInvite.workspace))
            .where(WorkspaceInvite.token == token)
        )
    ).scalar_one_or_none()
    if invite is None:
        raise HTTPException(status_code=404, detail="Invitation introuvable.")
    if invite.accepted_at is not None:
        raise HTTPException(status_code=410, detail="Invitation déjà acceptée.")
    if invite.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Invitation expirée.")
    return InvitePreviewOut(
        workspace_name=invite.workspace.name if invite.workspace else "",
        email=invite.email,
        role=invite.role,
        role_label=ROLE_LABELS.get(invite.role, invite.role),
        expires_at=invite.expires_at,
    )


@router.post("/invites/{token}/accept", response_model=InviteAcceptOut)
async def accept_invite(
    token: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    invite = (
        await db.execute(select(WorkspaceInvite).where(WorkspaceInvite.token == token))
    ).scalar_one_or_none()
    if invite is None:
        raise HTTPException(status_code=404, detail="Invitation introuvable.")
    if invite.accepted_at is not None:
        raise HTTPException(status_code=410, detail="Invitation déjà acceptée.")
    if invite.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Invitation expirée.")
    if user.email.lower() != invite.email.lower():
        raise HTTPException(
            status_code=403,
            detail="Cette invitation est destinée à un autre compte e-mail.",
        )

    existing = await get_membership(db, user.id, invite.workspace_id)
    if existing is None:
        db.add(
            WorkspaceMember(
                workspace_id=invite.workspace_id,
                user_id=user.id,
                role=invite.role,
            )
        )
    invite.accepted_at = datetime.now(timezone.utc)
    await db.commit()

    workspace = await db.get(Workspace, invite.workspace_id)
    perms = await get_user_permissions_in_workspace(db, user.id, invite.workspace_id)
    membership = await get_membership(db, user.id, invite.workspace_id)
    if workspace is None or membership is None:
        raise HTTPException(status_code=500, detail="Erreur lors de l'acceptation.")
    return InviteAcceptOut(
        workspace=_workspace_out(workspace, membership, perms),
        message="Invitation acceptée. Vous avez rejoint l'espace de travail.",
    )
