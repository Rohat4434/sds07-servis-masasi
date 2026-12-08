"""Zaman yardımcıları. Tüm zamanlar UTC olarak ISO 8601 formatında saklanır.

Servis fonksiyonları `now` parametresi alır; böylece testlerde zaman
dışarıdan verilerek SLA hesapları deterministik şekilde doğrulanabilir.
"""

from datetime import datetime, timezone


def now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def to_iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def parse(value: str | None) -> datetime | None:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt
