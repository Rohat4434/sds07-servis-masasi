"""Müşteri memnuniyeti anketleri (ISO 9001 9.1.2 - müşteri memnuniyeti)."""

import secrets
import sqlite3
from datetime import datetime

from .. import clock, config
from ..models import SurveyResponse
from ..workflow import WorkflowError
from . import improvements
from .notify import audit, notify

LOW_SCORE_THRESHOLD = 2


def create_survey(conn: sqlite3.Connection, ticket_id: int, now: datetime | None = None,
                  commit: bool = True) -> str:
    now = now or clock.now()
    existing = conn.execute("SELECT token FROM surveys WHERE ticket_id = ?", (ticket_id,)).fetchone()
    if existing:
        return existing["token"]
    token = secrets.token_urlsafe(16)
    conn.execute("INSERT INTO surveys (ticket_id, token, sent_at) VALUES (?, ?, ?)",
                 (ticket_id, token, clock.to_iso(now)))
    ticket = conn.execute("SELECT requester_email FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    notify(conn, "survey", ticket["requester_email"],
           f"#{ticket_id} talebiniz kapandı. Hizmetimizi değerlendirin: {config.BASE_URL}/survey/{token}",
           ticket_id=ticket_id, now=now)
    if commit:
        conn.commit()
    return token


def get_by_token(conn: sqlite3.Connection, token: str) -> dict:
    row = conn.execute(
        "SELECT s.*, t.title, t.requester_name FROM surveys s JOIN tickets t ON t.id = s.ticket_id"
        " WHERE s.token = ?", (token,)).fetchone()
    if row is None:
        raise LookupError("Anket bulunamadı.")
    return dict(row)


def submit(conn: sqlite3.Connection, token: str, response: SurveyResponse, now: datetime | None = None) -> dict:
    now = now or clock.now()
    survey = get_by_token(conn, token)
    if survey["responded_at"]:
        raise WorkflowError("Bu anket daha önce yanıtlanmış.")
    conn.execute(
        "UPDATE surveys SET responded_at = ?, overall = ?, speed = ?, communication = ?, resolved_ok = ?,"
        " comment = ? WHERE token = ?",
        (clock.to_iso(now), response.overall, response.speed, response.communication,
         int(response.resolved_ok), response.comment, token),
    )
    tid = survey["ticket_id"]
    audit(conn, survey["requester_name"], "survey_submitted", entity="survey", entity_id=survey["id"],
          ticket_id=tid, details=f"genel={response.overall}", now=now)
    if response.overall <= LOW_SCORE_THRESHOLD or not response.resolved_ok:
        reason = "sorun çözülmedi" if not response.resolved_ok else f"düşük puan ({response.overall}/5)"
        improvements.create_auto(
            conn, "survey", tid, f"Memnuniyetsizlik analizi: #{tid} {survey['title']}",
            f"Müşteri geri bildirimi: {reason}. Yorum: {response.comment or '-'}", now=now)
    conn.commit()
    return get_by_token(conn, token)


def list_responses(conn: sqlite3.Connection, limit: int = 100) -> list[dict]:
    rows = conn.execute(
        "SELECT s.*, t.title, t.priority, t.category FROM surveys s JOIN tickets t ON t.id = s.ticket_id"
        " WHERE s.responded_at IS NOT NULL ORDER BY s.responded_at DESC LIMIT ?", (limit,))
    return [dict(r) for r in rows]
