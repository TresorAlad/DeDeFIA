from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class SignupRequest(BaseModel):
    organization_name: str = Field(min_length=2, max_length=255)
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    accepted_terms: bool

    @field_validator("accepted_terms")
    @classmethod
    def must_accept_terms(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Vous devez accepter les CGU et la politique de confidentialité pour créer un compte.")
        return value


class DemoStatus(BaseModel):
    enabled: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    id: int
    organization_name: str
    full_name: str
    email: EmailStr
    can_bypass_ownership_verification: bool = False
    email_alerts_enabled: bool = True
    workspace_id: int | None = None
    workspace_name: str | None = None
    workspace_role: str | None = None
    workspace_role_label: str | None = None
    permissions: list[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class UserAlertsUpdate(BaseModel):
    email_alerts_enabled: bool


class UserUpdate(BaseModel):
    organization_name: str = Field(min_length=2, max_length=255)
    full_name: str = Field(min_length=2, max_length=255)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


DOMAIN_RE = r"^(?!-)[a-z0-9-]{1,63}(?<!-)(\.[a-z0-9-]{1,63}(?<!-))+$"


class PlatformCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    domain: str = Field(min_length=3, max_length=255)
    url: str = Field(min_length=3, max_length=512)

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value: str) -> str:
        import re

        cleaned = value.strip().lower()
        if not re.match(DOMAIN_RE, cleaned):
            raise ValueError("Domaine invalide. Exemple attendu : exemple.com")
        return cleaned

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("L'URL doit commencer par http:// ou https://")
        return cleaned


class PlatformUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=255)
    domain: str | None = Field(default=None, min_length=3, max_length=255)
    url: str | None = Field(default=None, min_length=3, max_length=512)

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, value: str | None) -> str | None:
        if value is None:
            return value
        import re

        cleaned = value.strip().lower()
        if not re.match(DOMAIN_RE, cleaned):
            raise ValueError("Domaine invalide. Exemple attendu : exemple.com")
        return cleaned

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned.lower().startswith(("http://", "https://")):
            raise ValueError("L'URL doit commencer par http:// ou https://")
        return cleaned


class PlatformOut(BaseModel):
    id: int
    name: str
    domain: str
    url: str
    verification_status: str
    verification_token: str | None = None
    schedule_enabled: bool = False
    schedule_interval: str | None = None
    schedule_engine: str = "scanners"
    next_scheduled_at: datetime | None = None
    alerts_enabled: bool = True
    has_ci_token: bool = False
    ci_min_score: int = 70
    ci_block_critical: bool = True

    baseline_audit_id: int | None = None
    webhook_url: str | None = None
    alert_score_threshold: int | None = None
    data_residency_zone: str | None = None

    model_config = {"from_attributes": True}


class PlatformMonitoringUpdate(BaseModel):
    baseline_audit_id: int | None = None
    webhook_url: str | None = Field(default=None, max_length=512)
    webhook_secret: str | None = Field(default=None, max_length=255)
    alert_score_threshold: int | None = Field(default=None, ge=0, le=100)
    data_residency_zone: str | None = Field(default=None, max_length=8)


class PlatformCiSettingsUpdate(BaseModel):
    ci_min_score: int | None = Field(default=None, ge=0, le=100)
    ci_block_critical: bool | None = None


class PlatformCiTokenOut(BaseModel):
    platform_id: int
    ci_token: str
    ci_min_score: int
    ci_block_critical: bool


class PlatformCiTokenStatus(BaseModel):
    platform_id: int
    has_ci_token: bool
    ci_min_score: int
    ci_block_critical: bool


class PlatformScheduleUpdate(BaseModel):
    schedule_enabled: bool | None = None
    schedule_interval: Literal["daily", "weekly", "monthly"] | None = None
    schedule_engine: str | None = None
    alerts_enabled: bool | None = None


class FindingOut(BaseModel):
    id: str | None = None
    type: str | None = None
    title: str | None = None
    severity: str | None = None
    description: str | None = None
    host: str | None = None
    port: int | None = None
    source: str | None = None
    confidence: Literal["confirmed", "probable", "info"] | None = None
    evidence: str | None = None
    cve: list[str] = []
    tags: list[str] = []


class StartAuditRequest(BaseModel):
    """Corps JSON du lancement d'audit."""

    engine: str = "scanners"
    scan_profile: Literal["quick", "standard", "deep"] = "standard"


class CiAuditRequest(BaseModel):
    engine: str = "scanners"
    min_score: int | None = Field(default=None, ge=0, le=100)
    block_critical: bool | None = None


class CiAuditOut(BaseModel):
    audit_id: int
    platform_id: int
    status: str
    engine: str = "scanners"


class CiAuditStatusOut(BaseModel):
    audit_id: int
    platform_id: int
    status: str
    score: float | None = None
    risk_level: str | None = None
    passed: bool | None = None
    pending: bool = False
    critical_count: int = 0
    reasons: list[str] = []
    report_url: str | None = None


class AuditOut(BaseModel):
    id: int
    platform_id: int
    status: str
    engine: str = "scanners"
    score: float | None = None
    risk_level: str | None = None
    created_at: datetime | None = None

    model_config = {"from_attributes": True}


class ComparableAuditOut(BaseModel):
    id: int
    score: float | None = None
    created_at: datetime | None = None


class CategoryChangeOut(BaseModel):
    label: str
    previous: float | None = None
    current: float | None = None
    delta: float | None = None


class DriftSignalOut(BaseModel):
    type: str
    severity: str
    title: str
    detail: str = ""


class AuditDiffOut(BaseModel):
    current_audit_id: int
    previous_audit_id: int | None = None
    current_created_at: datetime | None = None
    previous_created_at: datetime | None = None
    current_score: float | None = None
    previous_score: float | None = None
    score_delta: float | None = None
    improving: bool | None = None
    new_findings: list[Any] = []
    fixed_findings: list[Any] = []
    category_changes: list[CategoryChangeOut] = []
    alert_summary: list[str] = []
    drift_signals: list[DriftSignalOut] = []
    comparable_audits: list[ComparableAuditOut] = []


class ReportOut(BaseModel):
    audit_id: int
    status: str
    engine: str = "scanners"
    agent_graph: dict[str, Any] | None = None
    agent_run_name: str | None = None
    target: str | None = None
    public_token: str | None = None
    score: float | None = None
    risk_level: str | None = None
    categories: dict[str, Any] = {}
    coverage: float | None = None
    note: str | None = None
    summary: str | None = None
    findings: list[Any] = []
    recommendations: list[Any] = []
    plan_correction: list[Any] = []
    surface_hosts: list[Any] = []
    open_ports: list[Any] = []
    web_targets: list[Any] = []
    data_residency: dict[str, Any] | None = None
    scan_profile: str | None = None
    progress: list[Any] = []
    created_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    correction_tracking: dict[str, Any] = {}


class CorrectionTrackingUpdate(BaseModel):
    kind: Literal["recommendation", "plan"]
    index: int = Field(ge=0)
    status: Literal["corrige", "en_cours", "ignore"] | None = None
    assignee: str = Field(default="", max_length=255)


class CorrectionTrackingItem(BaseModel):
    index: int
    status: str | None = None
    updated_at: datetime | None = None
    assignee: str = ""


class PublicBadgeOut(BaseModel):
    score: float | None = None
    risk_level: str | None = None
    target: str | None = None
    audit_id: int
    finished_at: datetime | None = None
    public_url: str
    badge_svg_url: str


class ShareResponse(BaseModel):
    audit_id: int
    public_token: str
    public_url: str
    badge_url: str = ""
    embed_html: str = ""
    badge_svg_url: str = ""


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class ChatResponse(BaseModel):
    answer: str


class PolicyOut(BaseModel):
    audit_id: int
    platform_name: str
    domain: str
    score: float
    pssi_markdown: str


class ComplianceGapOut(BaseModel):
    framework: str
    framework_name: str
    theme: str
    article: str
    severity: str
    title: str
    description: str = ""
    remediation_priority: str = ""
    estimated_effort: str = ""


class ComplianceFrameworkOut(BaseModel):
    code: str
    name: str
    score: float
    gaps_count: int
    gaps: list[ComplianceGapOut] = []


class ComplianceOut(BaseModel):
    audit_id: int
    platform_name: str
    domain: str
    compliance_score: float
    compliance_level: str
    total_gaps: int
    frameworks: list[ComplianceFrameworkOut] = []


class DashboardStatsOut(BaseModel):
    score_moyen: float
    total_plateformes: int
    total_audits: int
    total_vulnerabilites: int
    repartition_severite: dict[str, int]
    repartition_categories: dict[str, float]
    derniers_audits: list[dict[str, Any]]


class PointHistorique(BaseModel):
    audit_id: int
    platform_id: int
    platform_name: str
    score: float
    risk_level: str
    date: datetime


class HistoriqueStatsOut(BaseModel):
    historique: list[PointHistorique]


WORKSPACE_ROLE = Literal["owner", "admin", "auditor", "reader"]


class WorkspaceOut(BaseModel):
    id: int
    name: str
    role: str
    role_label: str
    permissions: list[str] = Field(default_factory=list)
    created_at: datetime


class WorkspaceUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=255)


class MemberOut(BaseModel):
    user_id: int
    full_name: str
    email: EmailStr
    role: str
    role_label: str
    joined_at: datetime


class MemberRoleUpdate(BaseModel):
    role: WORKSPACE_ROLE


class WorkspaceMemberCreate(BaseModel):
    email: EmailStr
    role: WORKSPACE_ROLE = "reader"


class InviteCreate(BaseModel):
    email: EmailStr
    role: WORKSPACE_ROLE = "reader"


class InviteOut(BaseModel):
    id: int
    email: EmailStr
    role: str
    role_label: str
    token: str
    expires_at: datetime
    accepted_at: datetime | None = None
    invited_by_name: str | None = None
    created_at: datetime


class InvitePreviewOut(BaseModel):
    workspace_name: str
    email: EmailStr
    role: str
    role_label: str
    expires_at: datetime


class InviteAcceptOut(BaseModel):
    workspace: WorkspaceOut
    message: str

