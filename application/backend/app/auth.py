from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy.orm import joinedload

from app.config import get_settings
from app.db import get_db
from app.models import Audit, Platform, User

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer(auto_error=False)
settings = get_settings()


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)


def create_access_token(subject: str, uid: int | None = None) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload: dict = {"sub": subject, "exp": expire}
    if uid is not None:
        payload["uid"] = uid
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _decode_token(credentials: HTTPAuthorizationCredentials | None) -> dict:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentification requise")
    try:
        return jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton invalide") from exc


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> int:
    """Identité légère : l'id vient directement du JWT, sans requête DB.

    La grande majorité des endpoints n'ont besoin que de l'id du propriétaire
    pour filtrer ses ressources. On évite ainsi une requête SQL par appel.
    Pour les anciens jetons sans `uid`, on retombe sur une résolution par email.
    """
    payload = _decode_token(credentials)
    uid = payload.get("uid")
    if isinstance(uid, int):
        return uid
    email = payload.get("sub")
    if not email:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton invalide")
    result = await db.execute(select(User.id).where(User.email == email))
    found = result.scalar_one_or_none()
    if found is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable")
    return found


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    payload = _decode_token(credentials)
    email = payload.get("sub")
    uid = payload.get("uid")
    if not email and not isinstance(uid, int):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton invalide")

    if isinstance(uid, int):
        stmt = select(User).where(User.id == uid)
    else:
        stmt = select(User).where(User.email == email)
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utilisateur introuvable")
    return user


async def get_platform_from_ci_token(
    platform_id: int,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> Platform:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton CI requis")

    result = await db.execute(select(Platform).where(Platform.id == platform_id))
    platform = result.scalar_one_or_none()
    if platform is None:
        raise HTTPException(status_code=404, detail="Plateforme introuvable")
    if not platform.ci_token or credentials.credentials != platform.ci_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton CI invalide")
    return platform


async def get_audit_from_ci_token(
    audit_id: int,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> tuple[Audit, Platform]:
    if credentials is None or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton CI requis")

    result = await db.execute(
        select(Audit)
        .options(joinedload(Audit.score), joinedload(Audit.scan_result), joinedload(Audit.platform))
        .where(Audit.id == audit_id)
    )
    audit = result.unique().scalar_one_or_none()
    if audit is None or audit.platform is None:
        raise HTTPException(status_code=404, detail="Audit introuvable")

    platform = audit.platform
    if not platform.ci_token or credentials.credentials != platform.ci_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Jeton CI invalide")
    return audit, platform
