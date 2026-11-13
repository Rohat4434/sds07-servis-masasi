"""SLA izleme: açık talepleri tarar, uyarı / ihlal / eskalasyon olaylarını uygular."""

import sqlite3
from datetime import datetime

from .. import clock, config, sla
from ..models import OPEN_STATUSES, Priority, Status
from . import improvements
from .notify import audit, notify


def check_ticket(conn: sqlite3.Connection, t: dict, now: datetime) -> list[sla.SlaEvent]:
    result = sla.evaluate_ticket(t, now)
    if not result.updates:
        return result.events
    cols = ", ".join(f"{k} = ?" for k in result.updates)
    conn.execute(f"UPDATE tickets SET {cols} WHERE id = ?", [*result.updates.values(), t["id"]])

    tid = t["id"]
    for ev in result.events:
        if ev.kind == "warning":
            recipient = t["assignee"] or "servis-masasi@kurum.local"
            notify(conn, "sla_warning", recipient, ev.message, ticket_id=tid, now=now)
        elif ev.kind == "breach":
            recipient = t["assignee"] or "servis-masasi@kurum.local"
            notify(conn, "sla_breach", recipient, ev.message, ticket_id=tid, now=now)
            if ev.metric == "resolution" and t["priority"] in (Priority.P1, Priority.P2):
                improvements.create_auto(
                    conn, "sla_breach", tid, f"SLA ihlali kök neden analizi: #{tid} {t['title']}",
                    f"{t['priority']} öncelikli talep çözüm süresini aştı.", now=now)
        elif ev.kind == "escalation":
            notify(conn, "escalation", config.ESCALATION_CONTACTS[ev.level], ev.message, ticket_id=tid, now=now)
        audit(conn, "sla-monitor", f"sla_{ev.kind}", ticket_id=tid, details=ev.message, now=now)
    return result.events


def run_sla_check(conn: sqlite3.Connection, now: datetime | None = None) -> dict:
    now = now or clock.now()
    statuses = sorted(OPEN_STATUSES - {Status.ON_HOLD})
    rows = conn.execute(f"SELECT * FROM tickets WHERE status IN ({','.join('?' * len(statuses))})", statuses)
    summary = {"checked": 0, "warning": 0, "breach": 0, "escalation": 0}
    for row in [dict(r) for r in rows]:
        summary["checked"] += 1
        for ev in check_ticket(conn, row, now):
            summary[ev.kind] += 1
    conn.commit()
    return summary


def at_risk(conn: sqlite3.Connection, now: datetime | None = None, limit: int = 15) -> list[dict]:
    """Panelde gösterilecek, ihlal riski en yüksek açık talepler."""
    now = now or clock.now()
    statuses = sorted(OPEN_STATUSES)
    rows = [dict(r) for r in conn.execute(
        f"SELECT * FROM tickets WHERE status IN ({','.join('?' * len(statuses))})", statuses)]
    for r in rows:
        r["sla"] = sla.sla_state(r, now)
    rows = [r for r in rows if r["sla"]["state"] in ("warning", "breached")]
    rows.sort(key=lambda r: r["sla"]["remaining_seconds"] or 0)
    return rows[:limit]
