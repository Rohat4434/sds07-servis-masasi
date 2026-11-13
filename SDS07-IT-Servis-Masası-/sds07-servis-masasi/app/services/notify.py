"""Denetim kaydı (ISO 9001 7.5 - dokümante bilginin muhafazası) ve bildirimler."""

import logging
import sqlite3
from datetime import datetime

from .. import clock

log = logging.getLogger("servicedesk.notify")


def audit(conn: sqlite3.Connection, actor: str, action: str, *, entity: str = "ticket",
          entity_id: int | None = None, ticket_id: int | None = None, details: str | None = None,
          now: datetime | None = None) -> None:
    conn.execute(
        "INSERT INTO audit_log (ticket_id, entity, entity_id, action, actor, details, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (ticket_id, entity, entity_id if entity_id is not None else ticket_id, action, actor, details,
         clock.to_iso(now or clock.now())),
    )


def notify(conn: sqlite3.Connection, kind: str, recipient: str, message: str, *,
           ticket_id: int | None = None, now: datetime | None = None) -> None:
    """Bildirimi kaydeder. Gerçek ortamda burada SMTP / Teams / Slack entegrasyonu çağrılır."""
    conn.execute(
        "INSERT INTO notifications (ticket_id, kind, recipient, message, created_at) VALUES (?, ?, ?, ?, ?)",
        (ticket_id, kind, recipient, message, clock.to_iso(now or clock.now())),
    )
    log.info("[%s] -> %s: %s", kind.upper(), recipient, message)


def list_notifications(conn: sqlite3.Connection, limit: int = 50, kinds: list[str] | None = None) -> list[dict]:
    sql = "SELECT * FROM notifications"
    params: list = []
    if kinds:
        sql += f" WHERE kind IN ({','.join('?' * len(kinds))})"
        params.extend(kinds)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params)]


def audit_trail(conn: sqlite3.Connection, ticket_id: int | None = None, limit: int = 200) -> list[dict]:
    if ticket_id is None:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,))
    else:
        rows = conn.execute("SELECT * FROM audit_log WHERE ticket_id = ? ORDER BY id", (ticket_id,))
    return [dict(r) for r in rows]
