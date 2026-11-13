"""Incident ve Change süreç akışları (dokümante edilmiş prosedürün koddaki karşılığı).

Her talep yalnızca tabloda tanımlı geçişleri yapabilir. Geçiş kuralları
(çözüm notu, onaylayan kişi vb.) ISO 9001 madde 8.5.1 (kontrollü koşullar)
gereği yazılım tarafından zorunlu tutulur.
"""

from .models import STATUS_LABELS, ChangeType, Status, TicketType

S = Status

INCIDENT_FLOW: dict[Status, set[Status]] = {
    S.NEW: {S.ASSIGNED, S.IN_PROGRESS, S.CANCELLED},
    S.ASSIGNED: {S.IN_PROGRESS, S.ON_HOLD, S.RESOLVED, S.CANCELLED},
    S.IN_PROGRESS: {S.ON_HOLD, S.RESOLVED},
    S.ON_HOLD: {S.IN_PROGRESS},
    S.RESOLVED: {S.CLOSED, S.IN_PROGRESS},  # IN_PROGRESS = yeniden açma
    S.CLOSED: set(),
    S.CANCELLED: set(),
}

CHANGE_FLOW: dict[Status, set[Status]] = {
    S.NEW: {S.PENDING_APPROVAL, S.CANCELLED},
    S.PENDING_APPROVAL: {S.APPROVED, S.REJECTED},
    S.APPROVED: {S.IN_PROGRESS, S.CANCELLED},
    S.REJECTED: {S.CLOSED},
    S.IN_PROGRESS: {S.ON_HOLD, S.RESOLVED},
    S.ON_HOLD: {S.IN_PROGRESS},
    S.RESOLVED: {S.CLOSED, S.IN_PROGRESS},
    S.CLOSED: set(),
    S.CANCELLED: set(),
}

_ORDER = list(Status)


class WorkflowError(ValueError):
    """Süreç kuralına aykırı işlem."""


def allowed_transitions(ticket_type: str, status: str, change_type: str | None = None) -> list[Status]:
    flow = INCIDENT_FLOW if ticket_type == TicketType.INCIDENT else CHANGE_FLOW
    nxt = set(flow.get(Status(status), set()))
    # Standart değişiklikler önceden onaylıdır, CAB onayı gerekmez.
    if ticket_type == TicketType.CHANGE and status == S.NEW and change_type == ChangeType.STANDARD:
        nxt.add(S.APPROVED)
    return sorted(nxt, key=_ORDER.index)


def validate_transition(
    ticket: dict,
    new_status: str,
    *,
    note: str | None = None,
    approver: str | None = None,
    change_outcome: str | None = None,
) -> None:
    current = Status(ticket["status"])
    target = Status(new_status)
    allowed = allowed_transitions(ticket["ticket_type"], current, ticket.get("change_type"))
    if target not in allowed:
        raise WorkflowError(
            f"'{STATUS_LABELS[current]}' durumundan '{STATUS_LABELS[target]}' durumuna geçiş yapılamaz."
        )

    is_change = ticket["ticket_type"] == TicketType.CHANGE

    if target == S.RESOLVED and not (note or ticket.get("resolution_note")):
        raise WorkflowError("Talep çözüldü olarak işaretlenmeden önce çözüm notu girilmelidir.")
    if target == S.CANCELLED and not note:
        raise WorkflowError("İptal için gerekçe yazılmalıdır.")
    if target == S.ON_HOLD and not note:
        raise WorkflowError("Beklemeye alma gerekçesi yazılmalıdır (SLA saati durur).")
    if is_change:
        pre_approved = ticket.get("change_type") == ChangeType.STANDARD and current == S.NEW
        if target in (S.APPROVED, S.REJECTED) and not approver and not pre_approved:
            raise WorkflowError("Onay veya ret kararı için onaylayan kişi (CAB) belirtilmelidir.")
        if target == S.REJECTED and not note:
            raise WorkflowError("Ret gerekçesi yazılmalıdır.")
        if target == S.RESOLVED and not change_outcome:
            raise WorkflowError("Değişiklik tamamlanırken sonucu (başarılı / başarısız / geri alındı) seçilmelidir.")
