from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    get_current_user,
    get_current_user_id,
    hash_password,
    verify_password,
)
from app.config import get_settings
from app.db import get_db
from app.models import User
from app.privileges import ensure_user_privilege, user_can_bypass_ownership
from app.services.workspace_access import get_primary_workspace, get_user_permissions_in_workspace
from app.services.workspace_bootstrap import ensure_user_workspace
from app.workspace_roles import ROLE_LABELS
from app.schemas import (
    DemoStatus,
    LoginRequest,
    PasswordChange,
    SignupRequest,
    TokenResponse,
    UserOut,
    UserAlertsUpdate,
    UserUpdate,
)

router = APIRouter(prefix="/auth", tags=["auth"])


async def _user_out(db: AsyncSession, user: User) -> UserOut:
    bypass = await user_can_bypass_ownership(db, user)
    pair = await get_primary_workspace(db, user)
    if pair is None:
        workspace = await ensure_user_workspace(db, user)
        from app.services.workspace_access import get_membership

        membership = await get_membership(db, user.id, workspace.id)
        if membership is None:
            return UserOut(
                id=user.id,
                organization_name=user.organization_name,
                full_name=user.full_name,
                email=user.email,
                can_bypass_ownership_verification=bypass,
                email_alerts_enabled=bool(user.email_alerts_enabled),
            )
        pair = (workspace, membership)
    workspace, membership = pair
    perms = await get_user_permissions_in_workspace(db, user.id, workspace.id)
    return UserOut(
        id=user.id,
        organization_name=user.organization_name,
        full_name=user.full_name,
        email=user.email,
        can_bypass_ownership_verification=bypass,
        email_alerts_enabled=bool(user.email_alerts_enabled),
        workspace_id=workspace.id,
        workspace_name=workspace.name,
        workspace_role=membership.role,
        workspace_role_label=ROLE_LABELS.get(membership.role, membership.role),
        permissions=perms,
    )


@router.get("/me", response_model=UserOut)
async def me(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable")
    return await _user_out(db, user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: UserUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    user.full_name = payload.full_name.strip()
    user.organization_name = payload.organization_name.strip()
    await db.commit()
    await db.refresh(user)
    return await _user_out(db, user)


@router.patch("/me/alerts", response_model=UserOut)
async def update_my_alerts(
    payload: UserAlertsUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    user.email_alerts_enabled = payload.email_alerts_enabled
    await db.commit()
    await db.refresh(user)
    return await _user_out(db, user)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChange,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le mot de passe actuel est incorrect.",
        )
    if verify_password(payload.new_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le nouveau mot de passe doit être différent de l'ancien.",
        )
    user.hashed_password = hash_password(payload.new_password)
    await db.commit()


@router.post("/signup", response_model=TokenResponse)
async def signup(payload: SignupRequest, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email déjà utilisé")

    user = User(
        organization_name=payload.organization_name,
        full_name=payload.full_name,
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        terms_accepted_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    await ensure_user_privilege(db, user)
    await ensure_user_workspace(db, user)
    token = create_access_token(user.email, uid=user.id)
    return TokenResponse(access_token=token)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Identifiants invalides")
    return TokenResponse(access_token=create_access_token(user.email, uid=user.id))


@router.get("/demo", response_model=DemoStatus)
async def demo_status():
    """Indique au front si le mode test (connexion démo) est actif."""
    return DemoStatus(enabled=get_settings().allow_dev_auto_login)


@router.post("/demo-login", response_model=TokenResponse)
async def demo_login(db: AsyncSession = Depends(get_db)):
    """Mode test : connexion sans mot de passe (actif si ALLOW_DEV_AUTO_LOGIN=true).

    Crée au premier appel un compte démo (défaut demo@dede.local) puis retourne
    un jeton classique. Désactivé (404) dès que ALLOW_DEV_AUTO_LOGIN est false.
    """
    if not get_settings().allow_dev_auto_login:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mode démo désactivé")
    email = get_settings().demo_user_email
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            organization_name="Dede Test",
            full_name="Compte de démonstration",
            email=email,
            hashed_password=hash_password("demo-password-not-used"),
            terms_accepted_at=datetime.now(timezone.utc),
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
    await ensure_user_privilege(db, user)
    return TokenResponse(access_token=create_access_token(user.email, uid=user.id))
