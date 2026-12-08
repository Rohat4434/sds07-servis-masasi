"""SLA hesaplama motoru (saf fonksiyonlar, veritabanından bağımsız).

Kurallar:
* Hedef sürenin %75'i dolduğunda UYARI üretilir (bir kez).
* Hedef süre aşıldığında İHLAL kaydedilir ve talep eskale edilir.
* Çözüm süresinin %100 / %150 / %200'ü aşıldığında eskalasyon seviyesi
  1 / 2 / 3'e yükselir (L2 takım lideri -> servis masası müdürü -> BT direktörü).
* İlk yanıt hedefi aşılan talep en az seviye 1'e eskale edilir.
* "Beklemede" durumunda SLA saati durur; geçen süre paused_seconds'a eklenir.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import clock
from .models import SLA_STOPPED_STATUSES, Status

WARNING_RATIO = 0.75
ESCALATION_STEPS = [(1.0, 1), (1.5, 2), (2.0, 3)]
ESCALATION_LEVELS = {
    0: "L1 Servis Masası",
    1: "L2 Takım Lideri",
    2: "Servis Masası Müdürü",
    3: "BT Direktörü",
}


def due_dates(created: datetime, response_min: int, resolution_min: int, paused_seconds: int = 0):
    pause = timedelta(seconds=paused_seconds)
    return (
        created + timedelta(minutes=response_min) + pause,
        created + timedelta(minutes=resolution_min) + pause,
    )


def effective_elapsed(created: datetime, now: datetime, paused_seconds: int = 0,
                      hold_started: datetime | None = None) -> float:
    """SLA açısından geçen süre (saniye): bekleme süreleri düşülür."""
    elapsed = (now - created).total_seconds() - paused_seconds
    if hold_started is not None:
        elapsed -= (now - hold_started).total_seconds()
    return max(0.0, elapsed)


def ratio(elapsed_seconds: float, target_minutes: int) -> float:
    return elapsed_seconds / (target_minutes * 60)


def target_escalation_level(resolution_ratio: float, response_breached: bool) -> int:
    level = 0
    for threshold, lvl in ESCALATION_STEPS:
        if resolution_ratio >= threshold:
            level = lvl
    if response_breached:
        level = max(level, 1)
    return level


@dataclass
class SlaEvent:
    kind: str            # warning | breach | escalation
    metric: str | None   # response | resolution | None
    message: str
    level: int | None = None


@dataclass
class SlaEvaluation:
    updates: dict = field(default_factory=dict)
    events: list[SlaEvent] = field(default_factory=list)


def evaluate_ticket(t: dict, now: datetime) -> SlaEvaluation:
    """Tek bir talebin SLA durumunu değerlendirir; yapılacak güncellemeleri ve olayları döndürür."""
    result = SlaEvaluation()
    status = Status(t["status"])
    if status in SLA_STOPPED_STATUSES or status == Status.ON_HOLD:
        return result

    created = clock.parse(t["created_at"])
    elapsed = effective_elapsed(created, now, t["paused_seconds"], clock.parse(t.get("hold_started_at")))
    tid = t["id"]

    response_breached = bool(t["response_breached"])
    if not t["first_response_at"]:
        r = ratio(elapsed, t["response_target_min"])
        if r >= 1 and not response_breached:
            response_breached = True
            result.updates.update(response_breached=1, response_warned=1)
            result.events.append(SlaEvent("breach", "response",
                                          f"#{tid} ilk yanıt SLA'sı İHLAL edildi ({t['priority']})."))
        elif WARNING_RATIO <= r < 1 and not t["response_warned"]:
            result.updates["response_warned"] = 1
            result.events.append(SlaEvent("warning", "response",
                                          f"#{tid} ilk yanıt süresinin %{int(r * 100)}'i doldu."))

    rr = ratio(elapsed, t["resolution_target_min"])
    if rr >= 1 and not t["resolution_breached"]:
        result.updates.update(resolution_breached=1, resolution_warned=1)
        result.events.append(SlaEvent("breach", "resolution",
                                      f"#{tid} çözüm SLA'sı İHLAL edildi ({t['priority']})."))
    elif WARNING_RATIO <= rr < 1 and not t["resolution_warned"]:
        result.updates["resolution_warned"] = 1
        result.events.append(SlaEvent("warning", "resolution",
                                      f"#{tid} çözüm süresinin %{int(rr * 100)}'i doldu."))

    level = target_escalation_level(rr, response_breached)
    if level > t["escalation_level"]:
        result.updates["escalation_level"] = level
        result.events.append(SlaEvent("escalation", None,
                                      f"#{tid} seviye {level}'e eskale edildi: {ESCALATION_LEVELS[level]}.",
                                      level=level))
    return result


def sla_state(t: dict, now: datetime) -> dict:
    """Arayüz için SLA özetini üretir (kalan süre, yüzde, renk)."""
    status = Status(t["status"])
    created = clock.parse(t["created_at"])
    if status in SLA_STOPPED_STATUSES:
        state = "breached" if t["resolution_breached"] else "met"
        return {"state": state, "ratio": None, "remaining_seconds": None}
    if status == Status.ON_HOLD:
        return {"state": "paused", "ratio": None, "remaining_seconds": None}
    elapsed = effective_elapsed(created, now, t["paused_seconds"], clock.parse(t.get("hold_started_at")))
    rr = ratio(elapsed, t["resolution_target_min"])
    remaining = t["resolution_target_min"] * 60 - elapsed
    if rr >= 1:
        state = "breached"
    elif rr >= WARNING_RATIO or (not t["first_response_at"]
                                 and ratio(elapsed, t["response_target_min"]) >= WARNING_RATIO):
        state = "warning"
    else:
        state = "ok"
    return {"state": state, "ratio": rr, "remaining_seconds": remaining}
