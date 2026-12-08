"""Talep (Incident / Change) yaşam döngüsü servisleri."""

import sqlite3
from datetime import datetime, timedelta

from .. import clock, sla
from ..models import (
    OPEN_STATUSES, ChangeOutcome, Priority, Status, TicketCreate, TicketType, priority_from,
)
from ..workflow import WorkflowError, validate_transition
from . import improvements, surveys
from .notify import audit, notify


class NotFoundError(LookupError):
    pass


def get_policy(conn: sqlite3.Connection, priority: str) -> dict:
    row = conn.execute("SELECT * FROM sla_policies WHERE priority = ?", (priority,)).fetchone()
    if row is None:
        raise NotFoundError(f"{priority} için SLA politikası tanımlı değil.")
    return dict(row)


def list_policies(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM sla_policies ORDER BY priority")]


def update_policy(conn, priority: str, response_minutes: int, resolution_minutes: int,
                  actor: str = "yonetici", now: datetime | None = None) -> dict:
    old = get_policy(conn, priority)
    conn.execute("UPDATE sla_policies SET response_minutes = ?, resolution_minutes = ? WHERE priority = ?",
                 (response_minutes, resolution_minutes, priority))
    audit(conn, actor, "sla_policy_changed", entity="sla_policy", entity_id=None,
          details=f"{priority}: yanıt {old['response_minutes']}->{response_minutes} dk, "
                  f"çözüm {old['resolution_minutes']}->{resolution_minutes} dk", now=now)
    conn.commit()
    return get_policy(conn, priority)


def get_ticket(conn: sqlite3.Connection, ticket_id: int) -> dict:
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise NotFoundError(f"#{ticket_id} numaralı talep bulunamadı.")
    return dict(row)


def list_tickets(conn: sqlite3.Connection, *, status: str | None = None, ticket_type: str | None = None,
                 priority: str | None = None, q: str | None = None, open_only: bool = False,
                 limit: int = 300) -> list[dict]:
    sql = "SELECT * FROM tickets WHERE 1=1"
    params: list = []
    if status:
        sql += " AND status = ?"
        params.append(status)
    if ticket_type:
        sql += " AND ticket_type = ?"
        params.append(ticket_type)
    if priority:
        sql += " AND priority = ?"
        params.append(priority)
    if q:
        sql += " AND (title LIKE ? OR description LIKE ? OR requester_name LIKE ?)"
        params.extend([f"%{q}%"] * 3)
    if open_only:
        statuses = sorted(OPEN_STATUSES)
        sql += f" AND status IN ({','.join('?' * len(statuses))})"
        params.extend(statuses)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params)]


def comments(conn: sqlite3.Connection, ticket_id: int) -> list[dict]:
    return [dict(r) for r in conn.execute(
        "SELECT * FROM ticket_comments WHERE ticket_id = ? ORDER BY id", (ticket_id,))]


def _update(conn: sqlite3.Connection, ticket_id: int, fields: dict) -> None:
    cols = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE tickets SET {cols} WHERE id = ?", [*fields.values(), ticket_id])


def _mark_first_response(t: dict, upd: dict, now: datetime) -> None:
    if t["first_response_at"]:
        return
    upd["first_response_at"] = clock.to_iso(now)
    if now > clock.parse(t["response_due_at"]):
        upd["response_breached"] = 1


def create_ticket(conn: sqlite3.Connection, data: TicketCreate, actor: str = "portal",
                  now: datetime | None = None) -> int:
    now = now or clock.now()
    priority = data.priority or priority_from(data.impact, data.urgency)
    policy = get_policy(conn, priority)
    response_due, resolution_due = sla.due_dates(now, policy["response_minutes"], policy["resolution_minutes"])
    ts = clock.to_iso(now)
    cur = conn.execute(
        """INSERT INTO tickets (ticket_type, title, description, category, impact, urgency, priority, status,
               requester_name, requester_email, created_at, updated_at, response_target_min,
               resolution_target_min, response_due_at, resolution_due_at, change_type, risk_level,
               implementation_plan, rollback_plan, planned_start, planned_end)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (data.ticket_type, data.title, data.description, data.category, data.impact, data.urgency,
         priority, Status.NEW, data.requester_name, data.requester_email, ts, ts,
         policy["response_minutes"], policy["resolution_minutes"], clock.to_iso(response_due),
         clock.to_iso(resolution_due), data.change_type, data.risk_level, data.implementation_plan,
         data.rollback_plan, data.planned_start, data.planned_end),
    )
    tid = cur.lastrowid
    audit(conn, actor, "created", ticket_id=tid, details=f"{data.ticket_type} / {priority}", now=now)
    notify(conn, "info", data.requester_email,
           f"#{tid} numaralı talebiniz alındı. Öncelik {priority}; hedef ilk yanıt "
           f"{policy['response_minutes']} dk, hedef çözüm {policy['resolution_minutes'] // 60} saat.",
           ticket_id=tid, now=now)
    conn.commit()
    return tid


def assign(conn: sqlite3.Connection, ticket_id: int, assignee: str, support_level: int = 1,
           actor: str = "agent", now: datetime | None = None) -> dict:
    now = now or clock.now()
    t = get_ticket(conn, ticket_id)
    if Status(t["status"]) not in OPEN_STATUSES:
        raise WorkflowError("Kapanmış veya çözülmüş talep yeniden atanamaz.")
    upd = {"assignee": assignee, "support_level": support_level, "updated_at": clock.to_iso(now)}
    if t["ticket_type"] == TicketType.INCIDENT and t["status"] == Status.NEW:
        upd["status"] = Status.ASSIGNED
        _mark_first_response(t, upd, now)
    _update(conn, ticket_id, upd)
    details = f"{assignee} (L{support_level})"
    if support_level > t["support_level"]:
        details += f" — fonksiyonel eskalasyon L{t['support_level']}->L{support_level}"
    audit(conn, actor, "assigned", ticket_id=ticket_id, details=details, now=now)
    conn.commit()
    return get_ticket(conn, ticket_id)


def change_status(conn: sqlite3.Connection, ticket_id: int, new_status: str, actor: str = "agent", *,
                  note: str | None = None, approver: str | None = None,
                  change_outcome: str | None = None, now: datetime | None = None) -> dict:
    now = now or clock.now()
    t = get_ticket(conn, ticket_id)
    validate_transition(t, new_status, note=note, approver=approver, change_outcome=change_outcome)
    old = Status(t["status"])
    new = Status(new_status)
    upd: dict = {"status": new, "updated_at": clock.to_iso(now)}

    if old == Status.NEW and new != Status.CANCELLED:
        _mark_first_response(t, upd, now)

    if new == Status.ON_HOLD:
        upd["hold_started_at"] = clock.to_iso(now)

    resolution_due = clock.parse(t["resolution_due_at"])
    if old == Status.ON_HOLD:
        held = int((now - clock.parse(t["hold_started_at"])).total_seconds())
        resolution_due += timedelta(seconds=held)
        upd["paused_seconds"] = t["paused_seconds"] + held
        upd["hold_started_at"] = None
        upd["resolution_due_at"] = clock.to_iso(resolution_due)
        if not t["first_response_at"]:
            upd["response_due_at"] = clock.to_iso(clock.parse(t["response_due_at"]) + timedelta(seconds=held))

    if new == Status.RESOLVED:
        upd["resolved_at"] = clock.to_iso(now)
        upd["resolution_note"] = note or t["resolution_note"]
        if now > resolution_due:
            upd["resolution_breached"] = 1
    if old == Status.RESOLVED and new == Status.IN_PROGRESS:
        upd["reopen_count"] = t["reopen_count"] + 1
        upd["resolved_at"] = None
    if new == Status.CLOSED:
        upd["closed_at"] = clock.to_iso(now)
    if approver:
        upd["approver"] = approver
        upd["approval_note"] = note
    if change_outcome:
        upd["change_outcome"] = change_outcome

    _update(conn, ticket_id, upd)
    action = "reopened" if (old == Status.RESOLVED and new == Status.IN_PROGRESS) else "status_changed"
    audit(conn, actor, action, ticket_id=ticket_id, details=f"{old} -> {new}" + (f": {note}" if note else ""),
          now=now)

    if new == Status.RESOLVED:
        notify(conn, "info", t["requester_email"],
               f"#{ticket_id} talebiniz çözüldü. Çözüm uygun değilse yanıtlayarak yeniden açtırabilirsiniz.",
               ticket_id=ticket_id, now=now)
    if new == Status.CLOSED and (t["resolved_at"] or upd.get("resolved_at")):
        surveys.create_survey(conn, ticket_id, now=now, commit=False)
    if change_outcome in (ChangeOutcome.FAILED, ChangeOutcome.ROLLED_BACK):
        improvements.create_auto(conn, "change_failure", ticket_id,
                                 f"Başarısız değişiklik analizi: #{ticket_id} {t['title']}",
                                 f"Değişiklik sonucu: {change_outcome}. Kök neden analizi yapılmalı.", now=now)
    conn.commit()
    return get_ticket(conn, ticket_id)


def change_priority(conn: sqlite3.Connection, ticket_id: int, priority: str, reason: str,
                    actor: str = "agent", now: datetime | None = None) -> dict:
    """Önceliği değiştirir; SLA hedefleri oluşturulma anından itibaren yeniden hesaplanır."""
    now = now or clock.now()
    t = get_ticket(conn, ticket_id)
    if Status(t["status"]) not in OPEN_STATUSES:
        raise WorkflowError("Kapanmış talebin önceliği değiştirilemez.")
    Priority(priority)
    policy = get_policy(conn, priority)
    response_due, resolution_due = sla.due_dates(clock.parse(t["created_at"]), policy["response_minutes"],
                                                 policy["resolution_minutes"], t["paused_seconds"])
    upd = {
        "priority": priority, "updated_at": clock.to_iso(now),
        "response_target_min": policy["response_minutes"],
        "resolution_target_min": policy["resolution_minutes"],
        "response_due_at": clock.to_iso(response_due), "resolution_due_at": clock.to_iso(resolution_due),
    }
    if not t["response_breached"]:
        upd["response_warned"] = 0
    if not t["resolution_breached"]:
        upd["resolution_warned"] = 0
    _update(conn, ticket_id, upd)
    audit(conn, actor, "priority_changed", ticket_id=ticket_id,
          details=f"{t['priority']} -> {priority}: {reason}", now=now)
    conn.commit()
    return get_ticket(conn, ticket_id)


def add_comment(conn: sqlite3.Connection, ticket_id: int, author: str, body: str, is_public: bool = True,
                now: datetime | None = None) -> dict:
    now = now or clock.now()
    t = get_ticket(conn, ticket_id)
    conn.execute("INSERT INTO ticket_comments (ticket_id, author, body, is_public, created_at)"
                 " VALUES (?, ?, ?, ?, ?)", (ticket_id, author, body, int(is_public), clock.to_iso(now)))
    upd = {"updated_at": clock.to_iso(now)}
    if is_public and author != t["requester_name"]:
        _mark_first_response(t, upd, now)
    _update(conn, ticket_id, upd)
    audit(conn, author, "comment_added", ticket_id=ticket_id,
          details="müşteriye açık" if is_public else "iç not", now=now)
    conn.commit()
    return get_ticket(conn, ticket_id)
