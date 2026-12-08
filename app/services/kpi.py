"""ISO 9001 9.1 izleme, ölçme ve analiz: süreç performans göstergeleri (KPI).

Tanımlar (seçilen dönem [start, end) için):
* sla_response   : dönemde ilk yanıtı verilen taleplerden ilk yanıt SLA'sına uyanların yüzdesi
* sla_resolution : dönemde çözülen taleplerden çözüm SLA'sına uyanların yüzdesi
* mttr           : dönemde çözülen taleplerin ortalama çözüm süresi (bekleme süreleri hariç, saat)
* first_response : ortalama ilk yanıt süresi (dk)
* fcr            : dönemde çözülen incident'lardan L1'de, eskalasyonsuz ve yeniden açılmadan çözülenler
* reopen         : dönemde çözülen taleplerden en az bir kez yeniden açılanların yüzdesi
* csat           : dönemde yanıtlanan anketlerden 4-5 puan verenlerin yüzdesi
* csat_avg       : ortalama genel memnuniyet puanı
* survey_rate    : dönemde gönderilen anketlerden yanıtlananların yüzdesi
* change_success : dönemde tamamlanan değişikliklerden başarılı olanların yüzdesi
"""

import sqlite3
from datetime import date, datetime, timezone

from .. import clock
from . import notify
from ..db import DEFAULT_KPI_TARGETS
from ..models import OPEN_STATUSES, Priority, TicketType


def _pct(part: int, whole: int) -> float | None:
    return round(100.0 * part / whole, 1) if whole else None


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def targets(conn: sqlite3.Connection) -> dict[str, dict]:
    return {r["code"]: dict(r) for r in conn.execute("SELECT * FROM kpi_targets")}


def update_target(conn: sqlite3.Connection, code: str, target: float, actor: str = "yonetici") -> None:
    row = conn.execute("SELECT target FROM kpi_targets WHERE code = ?", (code,)).fetchone()
    if row is None:
        raise LookupError(f"KPI bulunamadı: {code}")
    conn.execute("UPDATE kpi_targets SET target = ? WHERE code = ?", (target, code))
    # Kalite hedefi değişiklikleri de denetim izine yazılır (ISO 9001 6.2 ve 7.5.3)
    notify.audit(conn, actor, "kpi_target_changed", entity="kpi_target", entity_id=None,
                 details=f"{code}: {row['target']}->{target}")
    conn.commit()


def _evaluate(value: float | None, target: dict) -> str:
    if value is None:
        return "na"
    ok = value >= target["target"] if target["direction"] == "min" else value <= target["target"]
    return "ok" if ok else "fail"


def raw_metrics(conn: sqlite3.Connection, start: datetime, end: datetime) -> dict:
    s, e = clock.to_iso(start), clock.to_iso(end)
    resolved = [dict(r) for r in conn.execute(
        "SELECT * FROM tickets WHERE resolved_at >= ? AND resolved_at < ?", (s, e))]
    responded = [dict(r) for r in conn.execute(
        "SELECT * FROM tickets WHERE first_response_at >= ? AND first_response_at < ?", (s, e))]
    surveys_sent = conn.execute("SELECT COUNT(*) FROM surveys WHERE sent_at >= ? AND sent_at < ?",
                                (s, e)).fetchone()[0]
    surveys_answered_of_sent = conn.execute(
        "SELECT COUNT(*) FROM surveys WHERE sent_at >= ? AND sent_at < ? AND responded_at IS NOT NULL",
        (s, e)).fetchone()[0]
    answers = [dict(r) for r in conn.execute(
        "SELECT overall FROM surveys WHERE responded_at >= ? AND responded_at < ?", (s, e))]
    created = conn.execute("SELECT COUNT(*) FROM tickets WHERE created_at >= ? AND created_at < ?",
                           (s, e)).fetchone()[0]

    def resolution_hours(t):
        secs = (clock.parse(t["resolved_at"]) - clock.parse(t["created_at"])).total_seconds() - t["paused_seconds"]
        return secs / 3600

    def response_minutes(t):
        return (clock.parse(t["first_response_at"]) - clock.parse(t["created_at"])).total_seconds() / 60

    incidents = [t for t in resolved if t["ticket_type"] == TicketType.INCIDENT]
    changes = [t for t in resolved if t["ticket_type"] == TicketType.CHANGE and t["change_outcome"]]
    scores = [a["overall"] for a in answers]

    return {
        "created": created,
        "resolved": len(resolved),
        "sla_response": _pct(sum(1 for t in responded if not t["response_breached"]), len(responded)),
        "sla_resolution": _pct(sum(1 for t in resolved if not t["resolution_breached"]), len(resolved)),
        "mttr": _avg([resolution_hours(t) for t in resolved]),
        "first_response": _avg([response_minutes(t) for t in responded]),
        "fcr": _pct(sum(1 for t in incidents if t["support_level"] == 1 and t["escalation_level"] == 0
                        and t["reopen_count"] == 0), len(incidents)),
        "reopen": _pct(sum(1 for t in resolved if t["reopen_count"] > 0), len(resolved)),
        "csat": _pct(sum(1 for x in scores if x >= 4), len(scores)),
        "csat_avg": round(sum(scores) / len(scores), 2) if scores else None,
        "survey_rate": _pct(surveys_answered_of_sent, surveys_sent),
        "change_success": _pct(sum(1 for t in changes if t["change_outcome"] == "successful"), len(changes)),
        "_samples": {
            "sla_response": len(responded), "sla_resolution": len(resolved), "mttr": len(resolved),
            "first_response": len(responded), "fcr": len(incidents), "reopen": len(resolved),
            "csat": len(scores), "csat_avg": len(scores), "survey_rate": surveys_sent,
            "change_success": len(changes),
        },
    }


def compute_kpis(conn: sqlite3.Connection, start: datetime, end: datetime) -> dict:
    raw = raw_metrics(conn, start, end)
    tgt = targets(conn)
    metrics = []
    for code, t in tgt.items():
        value = raw[code]
        metrics.append({
            "code": code, "name": t["name"], "value": value, "unit": t["unit"], "target": t["target"],
            "direction": t["direction"], "status": _evaluate(value, t), "sample": raw["_samples"][code],
        })
    order = [row[0] for row in DEFAULT_KPI_TARGETS]
    metrics.sort(key=lambda m: order.index(m["code"]) if m["code"] in order else 99)
    met = sum(1 for m in metrics if m["status"] == "ok")
    measured = sum(1 for m in metrics if m["status"] != "na")
    return {
        "start": clock.to_iso(start), "end": clock.to_iso(end),
        "created": raw["created"], "resolved": raw["resolved"],
        "metrics": metrics, "targets_met": met, "targets_measured": measured,
    }


def month_start(d: date) -> datetime:
    return datetime(d.year, d.month, 1, tzinfo=timezone.utc)


def add_months(dt: datetime, n: int) -> datetime:
    m = dt.month - 1 + n
    return dt.replace(year=dt.year + m // 12, month=m % 12 + 1, day=1)


def monthly_trend(conn: sqlite3.Connection, months: int = 6, now: datetime | None = None) -> list[dict]:
    now = now or clock.now()
    first = add_months(month_start(now.date()), -(months - 1))
    out = []
    for i in range(months):
        s = add_months(first, i)
        e = add_months(first, i + 1)
        raw = raw_metrics(conn, s, e)
        out.append({"month": s.strftime("%Y-%m"), "created": raw["created"], "resolved": raw["resolved"],
                    "sla_resolution": raw["sla_resolution"], "sla_response": raw["sla_response"],
                    "csat": raw["csat"], "mttr": raw["mttr"], "fcr": raw["fcr"]})
    return out


def priority_breakdown(conn: sqlite3.Connection, start: datetime, end: datetime) -> list[dict]:
    s, e = clock.to_iso(start), clock.to_iso(end)
    out = []
    for p in Priority:
        rows = [dict(r) for r in conn.execute(
            "SELECT resolution_breached FROM tickets WHERE priority = ? AND resolved_at >= ? AND resolved_at < ?",
            (p, s, e))]
        out.append({"priority": p.value, "resolved": len(rows),
                    "compliance": _pct(sum(1 for r in rows if not r["resolution_breached"]), len(rows))})
    return out


def category_breakdown(conn: sqlite3.Connection, start: datetime, end: datetime) -> list[dict]:
    rows = conn.execute(
        "SELECT category, COUNT(*) AS n, SUM(resolution_breached) AS breached FROM tickets"
        " WHERE created_at >= ? AND created_at < ? GROUP BY category ORDER BY n DESC",
        (clock.to_iso(start), clock.to_iso(end)))
    return [dict(r) for r in rows]


def backlog(conn: sqlite3.Connection) -> dict:
    statuses = sorted(OPEN_STATUSES)
    rows = conn.execute(f"SELECT status, COUNT(*) FROM tickets WHERE status IN ({','.join('?' * len(statuses))})"
                        " GROUP BY status", statuses).fetchall()
    by_status = {r[0]: r[1] for r in rows}
    open_improvements = conn.execute(
        "SELECT COUNT(*) FROM improvement_actions WHERE status != 'verified'").fetchone()[0]
    return {"open": sum(by_status.values()), "by_status": by_status, "open_improvements": open_improvements}
