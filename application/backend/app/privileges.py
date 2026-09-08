"""Privilèges utilisateur (bypass vérification de propriété pour l'équipe).

En production, le droit se lit depuis `TEAM_OWNERSHIP_BYPASS_EMAILS`
(liste d'emails de l'équipe ƉEƉE). La table `user_privileges` reste
synchronisée pour l'admin et le fallback hors liste.
"""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Platform, User, UserPrivilege


async def ensure_user_privilege(db: AsyncSession, user: User) -> UserPrivilege:
    """Crée la ligne de privilèges si absente (NULL = pas de bypass)."""
    result = await db.execute(
        select(UserPrivilege).where(UserPrivilege.user_id == user.id)
    )
    privilege = result.scalar_one_or_none()
    if privilege is not None:
        return privilege

    privilege = UserPrivilege(
        user_id=user.id,
        bypass_ownership_verification=None,
    )
    db.add(privilege)
    await db.commit()
    await db.refresh(privilege)
    return privilege


def can_bypass_ownership(privilege: UserPrivilege | None) -> bool:
    return bool(privilege and privilege.bypass_ownership_verification is True)


def email_is_team_member(email: str | None) -> bool:
    """True si l'email figure dans la liste d'équipe configurée."""
    if not email:
        return False
    allowlist = get_settings().team_bypass_email_set
    if not allowlist:
        return False
    return email.strip().lower() in allowlist


async def user_can_bypass_ownership(db: AsyncSession, user: User) -> bool:
    """Autorise le bypass uniquement pour l'équipe ƉEƉE.

    - Si `TEAM_OWNERSHIP_BYPASS_EMAILS` est renseignée : seule cette liste compte.
    - Sinon (dev local sans liste) : repli sur le flag en base.
    """
    allowlist = get_settings().team_bypass_email_set
    if allowlist:
        return email_is_team_member(user.email)

    privilege = await ensure_user_privilege(db, user)
    return can_bypass_ownership(privilege)


async def grant_ownership_bypass(db: AsyncSession, user: User) -> UserPrivilege:
    """Accorde le droit de contourner la vérification de propriété (usage admin)."""
    privilege = await ensure_user_privilege(db, user)
    if privilege.bypass_ownership_verification is not True:
        privilege.bypass_ownership_verification = True
        await db.commit()
        await db.refresh(privilege)
    return privilege


async def sync_team_bypass_privileges(db: AsyncSession) -> dict[str, int]:
    """Aligne `user_privileges` et les plateformes sur la liste d'équipe.

    - Accorde le bypass aux emails listés.
    - Retire le bypass aux autres comptes.
    - Remet en `pending` les plateformes des comptes hors équipe
      (vérifications obtenues via l'ancien auto-verify de démo).
    """
    allowlist = get_settings().team_bypass_email_set
    if not allowlist:
        return {"granted": 0, "revoked": 0, "platforms_reset": 0}

    users = (await db.execute(select(User))).scalars().all()
    team_ids: set[int] = set()
    granted = 0
    revoked = 0

    for user in users:
        is_team = email_is_team_member(user.email)
        privilege = await ensure_user_privilege(db, user)
        if is_team:
            team_ids.add(user.id)
            if privilege.bypass_ownership_verification is not True:
                privilege.bypass_ownership_verification = True
                granted += 1
        elif privilege.bypass_ownership_verification is True:
            privilege.bypass_ownership_verification = False
            revoked += 1

    platforms_reset = 0
    if team_ids:
        result = await db.execute(
            update(Platform)
            .where(
                Platform.verification_status == "verified",
                Platform.owner_id.notin_(team_ids),
            )
            .values(verification_status="pending")
        )
        platforms_reset = result.rowcount or 0
    else:
        result = await db.execute(
            update(Platform)
            .where(Platform.verification_status == "verified")
            .values(verification_status="pending")
        )
        platforms_reset = result.rowcount or 0

    await db.commit()
    return {
        "granted": granted,
        "revoked": revoked,
        "platforms_reset": platforms_reset,
    }
