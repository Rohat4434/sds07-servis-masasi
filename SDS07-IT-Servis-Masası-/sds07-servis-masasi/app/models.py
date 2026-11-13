"""Alan modeli: sabitler, durumlar ve giriş doğrulama şemaları (Pydantic)."""

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class TicketType(StrEnum):
    INCIDENT = "incident"
    CHANGE = "change"


class Priority(StrEnum):
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


class Status(StrEnum):
    NEW = "new"
    ASSIGNED = "assigned"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    RESOLVED = "resolved"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class ChangeType(StrEnum):
    STANDARD = "standard"    # önceden onaylı, düşük riskli
    NORMAL = "normal"        # CAB onayı gerekir
    EMERGENCY = "emergency"  # acil, hızlandırılmış onay


class ChangeOutcome(StrEnum):
    SUCCESSFUL = "successful"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


class ImprovementStatus(StrEnum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    DONE = "done"          # aksiyon uygulandı
    VERIFIED = "verified"  # etkinliği doğrulandı (ISO 9001 10.2.1 d)


# SLA saatinin işlemediği durumlar
FINAL_STATUSES = {Status.CLOSED, Status.CANCELLED}
SLA_STOPPED_STATUSES = {Status.RESOLVED, Status.CLOSED, Status.CANCELLED, Status.REJECTED}
OPEN_STATUSES = {s for s in Status} - SLA_STOPPED_STATUSES

STATUS_LABELS = {
    Status.NEW: "Yeni",
    Status.ASSIGNED: "Atandı",
    Status.PENDING_APPROVAL: "Onay Bekliyor",
    Status.APPROVED: "Onaylandı",
    Status.REJECTED: "Reddedildi",
    Status.IN_PROGRESS: "Çalışılıyor",
    Status.ON_HOLD: "Beklemede",
    Status.RESOLVED: "Çözüldü",
    Status.CLOSED: "Kapandı",
    Status.CANCELLED: "İptal",
}

TYPE_LABELS = {TicketType.INCIDENT: "Olay (Incident)", TicketType.CHANGE: "Değişiklik (Change)"}
CHANGE_TYPE_LABELS = {"standard": "Standart", "normal": "Normal", "emergency": "Acil"}
OUTCOME_LABELS = {"successful": "Başarılı", "failed": "Başarısız", "rolled_back": "Geri alındı"}
IMPROVEMENT_LABELS = {
    "open": "Açık", "in_progress": "Uygulanıyor", "done": "Uygulandı", "verified": "Etkinliği doğrulandı",
}
SOURCE_LABELS = {
    "survey": "Müşteri anketi", "sla_breach": "SLA ihlali", "change_failure": "Başarısız değişiklik",
    "manual": "Manuel / iç denetim",
}
CATEGORIES = ["Donanım", "Yazılım", "Ağ", "E-posta", "Erişim / Yetki", "Sunucu", "Güvenlik", "Genel"]


def priority_from(impact: int, urgency: int) -> Priority:
    """ITIL etki × aciliyet matrisi (1 = yüksek, 3 = düşük)."""
    score = impact + urgency
    if score <= 2:
        return Priority.P1
    if score == 3:
        return Priority.P2
    if score == 4:
        return Priority.P3
    return Priority.P4


EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class TicketCreate(BaseModel):
    ticket_type: TicketType = TicketType.INCIDENT
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=5000)
    category: str = "Genel"
    impact: int = Field(default=2, ge=1, le=3)
    urgency: int = Field(default=2, ge=1, le=3)
    priority: Priority | None = None
    requester_name: str = Field(min_length=2, max_length=100)
    requester_email: str = Field(pattern=EMAIL_PATTERN)
    # Change alanları
    change_type: ChangeType | None = None
    risk_level: str | None = Field(default=None, pattern=r"^(low|medium|high)$")
    implementation_plan: str | None = None
    rollback_plan: str | None = None
    planned_start: str | None = None
    planned_end: str | None = None

    @model_validator(mode="after")
    def _change_rules(self):
        if self.ticket_type == TicketType.CHANGE:
            if self.change_type is None:
                raise ValueError("Değişiklik talebinde değişiklik tipi zorunludur.")
            if not self.rollback_plan:
                raise ValueError("Değişiklik talebinde geri dönüş (rollback) planı zorunludur.")
        return self


class StatusChange(BaseModel):
    status: Status
    actor: str = "agent"
    note: str | None = None
    approver: str | None = None
    change_outcome: ChangeOutcome | None = None


class AssignRequest(BaseModel):
    assignee: str = Field(min_length=2)
    support_level: int = Field(default=1, ge=1, le=3)
    actor: str = "agent"


class PriorityChange(BaseModel):
    priority: Priority
    reason: str = Field(min_length=3)
    actor: str = "agent"


class CommentCreate(BaseModel):
    author: str = Field(min_length=2)
    body: str = Field(min_length=1, max_length=5000)
    is_public: bool = True


class SurveyResponse(BaseModel):
    overall: int = Field(ge=1, le=5)
    speed: int = Field(ge=1, le=5)
    communication: int = Field(ge=1, le=5)
    resolved_ok: bool
    comment: str | None = Field(default=None, max_length=2000)


class ImprovementCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    source: str = "manual"
    ticket_id: int | None = None
    owner: str = Field(min_length=2)
    due_date: str | None = None


class ImprovementUpdate(BaseModel):
    status: ImprovementStatus
    actor: str = "kalite"
    root_cause: str | None = None
    action_plan: str | None = None
    effectiveness_note: str | None = None


class SlaPolicyUpdate(BaseModel):
    response_minutes: int = Field(gt=0)
    resolution_minutes: int = Field(gt=0)

    @model_validator(mode="after")
    def _order(self):
        if self.resolution_minutes < self.response_minutes:
            raise ValueError("Çözüm süresi ilk yanıt süresinden kısa olamaz.")
        return self
