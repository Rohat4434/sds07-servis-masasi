"""Web arayüzü için şablon bağlamları ve Jinja2 filtreleri.

Bu modül FastAPI'ye bağımlı değildir; böylece sayfalar testlerde doğrudan
Jinja2 ile render edilerek doğrulanabilir.
"""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import clock, i18n, sla
from .models import (
    CATEGORIES, CHANGE_TYPE_LABELS, IMPROVEMENT_LABELS, OUTCOME_LABELS, SOURCE_LABELS, STATUS_LABELS,
    TYPE_LABELS, Priority, Status, TicketType,
)
from .services import improvements, kpi, notify, sla_monitor, surveys, tickets
from .workflow import allowed_transitions

TEMPLATE_DIR = Path(__file__).parent / "templates"


def fmt_dt(value: str | None) -> str:
    """UTC ISO zamanı Türkiye saatine (UTC+3) çevirerek gösterir."""
    dt = clock.parse(value)
    if dt is None:
        return "—"
    return (dt + timedelta(hours=3)).strftime("%d.%m.%Y %H:%M")


def fmt_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    sign = "-" if seconds < 0 else ""
    s = abs(int(seconds))
    d, rem = divmod(s, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    du, hu, mu = ("d", "h", "m") if i18n.current_lang.get() == "en" else ("g", "s", "dk")
    if d:
        return f"{sign}{d}{du} {h}{hu}"
    if h:
        return f"{sign}{h}{hu} {m}{mu}"
    return f"{sign}{m}{mu}"


def fmt_value(value, unit: str = "") -> str:
    if value is None:
        return "—"
    if unit == "%":
        return f"{value:g}%" if i18n.current_lang.get() == "en" else f"%{value:g}"
    return f"{value:g} {i18n.translate(unit)}".strip()


def configure(env: Environment) -> Environment:
    env.filters["dt"] = fmt_dt
    env.filters["duration"] = fmt_duration
    env.filters["kpi"] = fmt_value
    env.filters["tr"] = i18n.translate
    env.globals.update(
        _=i18n.translate, lang=i18n.current_lang.get,
        STATUS_LABELS={str(k): v for k, v in STATUS_LABELS.items()},
        TYPE_LABELS={str(k): v for k, v in TYPE_LABELS.items()},
        CHANGE_TYPE_LABELS=CHANGE_TYPE_LABELS, OUTCOME_LABELS=OUTCOME_LABELS,
        IMPROVEMENT_LABELS=IMPROVEMENT_LABELS, SOURCE_LABELS=SOURCE_LABELS,
        ESCALATION_LEVELS=sla.ESCALATION_LEVELS, CATEGORIES=CATEGORIES,
        PRIORITIES=[p.value for p in Priority], STATUSES=[s.value for s in Status],
    )
    return env


def make_env() -> Environment:
    return configure(Environment(loader=FileSystemLoader(TEMPLATE_DIR), autoescape=select_autoescape()))


def period_bounds(days: int, now: datetime) -> tuple[datetime, datetime]:
    return now - timedelta(days=days), now + timedelta(seconds=1)


def dashboard_context(conn: sqlite3.Connection, days: int = 30, now: datetime | None = None) -> dict:
    now = now or clock.now()
    start, end = period_bounds(days, now)
    return {
        "days": days,
        "kpis": kpi.compute_kpis(conn, start, end),
        "trend": kpi.monthly_trend(conn, 6, now),
        "by_priority": kpi.priority_breakdown(conn, start, end),
        "by_category": kpi.category_breakdown(conn, start, end),
        "backlog": kpi.backlog(conn),
        "at_risk": sla_monitor.at_risk(conn, now),
        "alerts": notify.list_notifications(conn, 10, kinds=["sla_warning", "sla_breach", "escalation"]),
    }


def ticket_list_context(conn: sqlite3.Connection, filters: dict, now: datetime | None = None) -> dict:
    now = now or clock.now()
    rows = tickets.list_tickets(conn, **{k: v for k, v in filters.items() if v})
    for r in rows:
        r["sla"] = sla.sla_state(r, now)
    return {"tickets": rows, "filters": filters}


def ticket_detail_context(conn: sqlite3.Connection, ticket_id: int, now: datetime | None = None) -> dict:
    now = now or clock.now()
    t = tickets.get_ticket(conn, ticket_id)
    survey = conn.execute("SELECT * FROM surveys WHERE ticket_id = ?", (ticket_id,)).fetchone()
    return {
        "t": t,
        "sla": sla.sla_state(t, now),
        "transitions": [s.value for s in allowed_transitions(t["ticket_type"], t["status"], t["change_type"])],
        "comments": tickets.comments(conn, ticket_id),
        "audit": notify.audit_trail(conn, ticket_id),
        "survey": dict(survey) if survey else None,
        "is_change": t["ticket_type"] == TicketType.CHANGE,
    }


def improvements_context(conn: sqlite3.Connection) -> dict:
    return {"items": improvements.list_all(conn)}


def surveys_context(conn: sqlite3.Connection) -> dict:
    return {"responses": surveys.list_responses(conn, 100)}


def settings_context(conn: sqlite3.Connection) -> dict:
    return {"policies": tickets.list_policies(conn), "targets": list(kpi.targets(conn).values())}
