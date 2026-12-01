from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_name: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    email_alerts_enabled: Mapped[bool] = mapped_column(default=True)
    terms_accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    platforms: Mapped[list["Platform"]] = relationship(back_populates="owner")
    privilege: Mapped["UserPrivilege | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    workspace_memberships: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class UserPrivilege(Base):
    """Privilèges par utilisateur.

    Pour un nouvel inscrit, `bypass_ownership_verification` reste NULL :
    chaque plateforme ajoutée doit être prouvée avant audit.
    Pour les membres de l'équipe, passer le flag à True en base.
    """

    __tablename__ = "user_privileges"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    bypass_ownership_verification: Mapped[bool | None] = mapped_column(nullable=True, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="privilege")


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    members: Mapped[list["WorkspaceMember"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )
    invites: Mapped[list["WorkspaceInvite"]] = relationship(
        back_populates="workspace", cascade="all, delete-orphan"
    )
    platforms: Mapped[list["Platform"]] = relationship(back_populates="workspace")


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[str] = mapped_column(String(32), default="reader")
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workspace: Mapped["Workspace"] = relationship(back_populates="members")
    user: Mapped["User"] = relationship(back_populates="workspace_memberships")


class WorkspaceInvite(Base):
    __tablename__ = "workspace_invites"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), index=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    role: Mapped[str] = mapped_column(String(32), default="reader")
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    invited_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    workspace: Mapped["Workspace"] = relationship(back_populates="invites")


class Platform(Base):
    __tablename__ = "platforms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(255))
    domain: Mapped[str] = mapped_column(String(255), index=True)
    url: Mapped[str] = mapped_column(String(512))
    verification_status: Mapped[str] = mapped_column(String(50), default="pending")
    verification_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    schedule_enabled: Mapped[bool] = mapped_column(default=False)
    schedule_interval: Mapped[str | None] = mapped_column(String(20), nullable=True)
    schedule_engine: Mapped[str] = mapped_column(String(20), default="scanners")
    next_scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alerts_enabled: Mapped[bool] = mapped_column(default=True)
    ci_token: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    ci_min_score: Mapped[int] = mapped_column(default=70)
    ci_block_critical: Mapped[bool] = mapped_column(default=True)
    baseline_audit_id: Mapped[int | None] = mapped_column(ForeignKey("audits.id"), nullable=True)
    webhook_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    webhook_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    alert_score_threshold: Mapped[int | None] = mapped_column(nullable=True)
    data_residency_zone: Mapped[str | None] = mapped_column(String(8), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    owner: Mapped["User"] = relationship(back_populates="platforms")
    workspace: Mapped["Workspace | None"] = relationship(back_populates="platforms")
    audits: Mapped[list["Audit"]] = relationship(
        back_populates="platform",
        foreign_keys="Audit.platform_id",
    )
    baseline_audit: Mapped["Audit | None"] = relationship(
        foreign_keys=[baseline_audit_id],
    )


class Audit(Base):
    __tablename__ = "audits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platforms.id"), index=True)
    status: Mapped[str] = mapped_column(String(50), default="queued")
    trigger: Mapped[str] = mapped_column(String(20), default="manual")
    # Moteur d'audit utilisé : "scanners" (engine classique) ou "agents" (dede-agent).
    engine: Mapped[str] = mapped_column(String(20), default="scanners")
    scan_profile: Mapped[str] = mapped_column(String(20), default="standard")
    # Nom du run dede-agent (audit-xxxxxx) quand engine == "agents".
    agent_run_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Snapshot du graphe d'orchestration des agents (transcript) à la fin du run.
    agent_graph: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Jeton public optionnel pour le partage de rapport en lecture seule
    public_token: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)
    # Suivi étape par étape (bande de suivi UI) : liste de dicts {key, label, status, at, detail}
    progress_json: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    platform: Mapped["Platform"] = relationship(
        back_populates="audits",
        foreign_keys="Audit.platform_id",
    )
    scan_result: Mapped["ScanResult | None"] = relationship(back_populates="audit", uselist=False)
    score: Mapped["Score | None"] = relationship(back_populates="audit", uselist=False)


class ScanResult(Base):
    __tablename__ = "scan_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id"), unique=True)
    raw_json: Mapped[dict] = mapped_column(JSON, default=dict)
    analysis_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    correction_tracking_json: Mapped[dict | list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    audit: Mapped["Audit"] = relationship(back_populates="scan_result")


class Score(Base):
    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    audit_id: Mapped[int] = mapped_column(ForeignKey("audits.id"), unique=True)
    global_score: Mapped[float] = mapped_column(Float, default=0)
    risk_level: Mapped[str] = mapped_column(String(50), default="Inconnu")
    categories: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    audit: Mapped["Audit"] = relationship(back_populates="score")


class FindingRecord(Base):
    """Inventaire persistant des findings par plateforme."""

    __tablename__ = "finding_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey("platforms.id"), index=True)
    fingerprint: Mapped[str] = mapped_column(String(512), index=True)
    status: Mapped[str] = mapped_column(String(32), default="open")
    title: Mapped[str] = mapped_column(String(512))
    severity: Mapped[str] = mapped_column(String(32), default="info")
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_seen_audit_id: Mapped[int | None] = mapped_column(ForeignKey("audits.id"), nullable=True)
    last_seen_audit_id: Mapped[int | None] = mapped_column(ForeignKey("audits.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

