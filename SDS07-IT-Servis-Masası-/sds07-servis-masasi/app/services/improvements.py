"""Düzeltici faaliyet ve sürekli iyileştirme kayıtları (ISO 9001 10.2 / 10.3, PDCA)."""

import sqlite3
from datetime import datetime, timedelta

from .. import clock, config
from ..models import ImprovementCreate, ImprovementStatus
from ..workflow import WorkflowError
from .notify import audit, notify

FLOW = {
    ImprovementStatus.OPEN: {ImprovementStatus.IN_PROGRESS},
    ImprovementStatus.IN_PROGRESS: {ImprovementStatus.DONE},
    ImprovementStatus.DONE: {ImprovementStatus.VERIFIED, ImprovementStatus.IN_PROGRESS},
    ImprovementStatus.VERIFIED: set(),
}


def create(conn: sqlite3.Connection, data: ImprovementCreate, actor: str = "kalite",
           now: datetime | None = None, commit: bool = True) -> int:
    now = now or clock.now()
    cur = conn.execute(
        "INSERT INTO improvement_actions (source, ticket_id, title, description, owner, due_date, status,"
        " created_at) VALUES (?, ?, ?, ?, ?, ?, 'open', ?)",
        (data.source, data.ticket_id, data.title, data.description, data.owner, data.due_date,
         clock.to_iso(now)),
    )
    iid = cur.lastrowid
    audit(conn, actor, "improvement_created", entity="improvement", entity_id=iid, ticket_id=data.ticket_id,
          details=data.title, now=now)
    if commit:
        conn.commit()
    return iid


def create_auto(conn: sqlite3.Connection, source: str, ticket_id: int, title: str, description: str,
                now: datetime | None = None) -> int | None:
    """Sistem tarafından otomatik açılan düzeltici faaliyet. Aynı kaynak+talep için tekrar açılmaz."""
    exists = conn.execute("SELECT id FROM improvement_actions WHERE source = ? AND ticket_id = ?",
                          (source, ticket_id)).fetchone()
    if exists:
        return None
    now = now or clock.now()
    due = (now + timedelta(days=14)).date().isoformat()
    iid = create(conn, ImprovementCreate(title=title, description=description, source=source,
                                         ticket_id=ticket_id, owner=config.QUALITY_TEAM, due_date=due),
                 actor="sistem", now=now, commit=False)
    notify(conn, "improvement", config.QUALITY_TEAM, f"Yeni düzeltici faaliyet #{iid}: {title}",
           ticket_id=ticket_id, now=now)
    return iid


def get(conn: sqlite3.Connection, improvement_id: int) -> dict:
    row = conn.execute("SELECT * FROM improvement_actions WHERE id = ?", (improvement_id,)).fetchone()
    if row is None:
        raise LookupError(f"#{improvement_id} numaralı iyileştirme kaydı bulunamadı.")
    return dict(row)


def list_all(conn: sqlite3.Connection, status: str | None = None) -> list[dict]:
    if status:
        rows = conn.execute("SELECT * FROM improvement_actions WHERE status = ? ORDER BY id DESC", (status,))
    else:
        rows = conn.execute("SELECT * FROM improvement_actions ORDER BY id DESC")
    return [dict(r) for r in rows]


def update_status(conn: sqlite3.Connection, improvement_id: int, new_status: str, actor: str = "kalite", *,
                  root_cause: str | None = None, action_plan: str | None = None,
                  effectiveness_note: str | None = None, now: datetime | None = None) -> dict:
    now = now or clock.now()
    item = get(conn, improvement_id)
    old = ImprovementStatus(item["status"])
    new = ImprovementStatus(new_status)
    if new not in FLOW[old]:
        raise WorkflowError(f"İyileştirme kaydı '{old}' durumundan '{new}' durumuna geçemez.")
    root_cause = root_cause or item["root_cause"]
    action_plan = action_plan or item["action_plan"]
    if new == ImprovementStatus.IN_PROGRESS and not (root_cause and action_plan):
        raise WorkflowError("Uygulamaya geçmeden önce kök neden ve aksiyon planı girilmelidir.")
    if new == ImprovementStatus.VERIFIED and not effectiveness_note:
        raise WorkflowError("Kapatmadan önce etkinlik doğrulama notu yazılmalıdır (ISO 9001 10.2.1).")
    conn.execute(
        "UPDATE improvement_actions SET status = ?, root_cause = ?, action_plan = ?,"
        " effectiveness_note = COALESCE(?, effectiveness_note), closed_at = ? WHERE id = ?",
        (new, root_cause, action_plan, effectiveness_note,
         clock.to_iso(now) if new == ImprovementStatus.VERIFIED else None, improvement_id),
    )
    audit(conn, actor, "improvement_status", entity="improvement", entity_id=improvement_id,
          ticket_id=item["ticket_id"], details=f"{old} -> {new}", now=now)
    conn.commit()
    return get(conn, improvement_id)
