"""SQLite veritabanı bağlantısı ve şema."""

import sqlite3

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS sla_policies (
    priority            TEXT PRIMARY KEY,
    response_minutes    INTEGER NOT NULL CHECK (response_minutes > 0),
    resolution_minutes  INTEGER NOT NULL CHECK (resolution_minutes > 0),
    description         TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tickets (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_type           TEXT NOT NULL CHECK (ticket_type IN ('incident', 'change')),
    title                 TEXT NOT NULL,
    description           TEXT NOT NULL DEFAULT '',
    category              TEXT NOT NULL DEFAULT 'Genel',
    impact                INTEGER NOT NULL DEFAULT 2,
    urgency               INTEGER NOT NULL DEFAULT 2,
    priority              TEXT NOT NULL,
    status                TEXT NOT NULL,
    requester_name        TEXT NOT NULL,
    requester_email       TEXT NOT NULL,
    assignee              TEXT,
    support_level         INTEGER NOT NULL DEFAULT 1,
    escalation_level      INTEGER NOT NULL DEFAULT 0,
    created_at            TEXT NOT NULL,
    updated_at            TEXT NOT NULL,
    first_response_at     TEXT,
    resolved_at           TEXT,
    closed_at             TEXT,
    response_target_min   INTEGER NOT NULL,
    resolution_target_min INTEGER NOT NULL,
    response_due_at       TEXT NOT NULL,
    resolution_due_at     TEXT NOT NULL,
    hold_started_at       TEXT,
    paused_seconds        INTEGER NOT NULL DEFAULT 0,
    response_warned       INTEGER NOT NULL DEFAULT 0,
    resolution_warned     INTEGER NOT NULL DEFAULT 0,
    response_breached     INTEGER NOT NULL DEFAULT 0,
    resolution_breached   INTEGER NOT NULL DEFAULT 0,
    reopen_count          INTEGER NOT NULL DEFAULT 0,
    resolution_note       TEXT,
    -- Change Management alanları
    change_type           TEXT,
    risk_level            TEXT,
    implementation_plan   TEXT,
    rollback_plan         TEXT,
    planned_start         TEXT,
    planned_end           TEXT,
    approver              TEXT,
    approval_note         TEXT,
    change_outcome        TEXT
);
CREATE INDEX IF NOT EXISTS ix_tickets_status ON tickets(status);
CREATE INDEX IF NOT EXISTS ix_tickets_resolved ON tickets(resolved_at);

CREATE TABLE IF NOT EXISTS ticket_comments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id   INTEGER NOT NULL REFERENCES tickets(id),
    author      TEXT NOT NULL,
    body        TEXT NOT NULL,
    is_public   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id   INTEGER,
    entity      TEXT NOT NULL,
    entity_id   INTEGER,
    action      TEXT NOT NULL,
    actor       TEXT NOT NULL,
    details     TEXT,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_audit_ticket ON audit_log(ticket_id);

CREATE TABLE IF NOT EXISTS notifications (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id   INTEGER,
    kind        TEXT NOT NULL,
    recipient   TEXT NOT NULL,
    message     TEXT NOT NULL,
    is_read     INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS surveys (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id       INTEGER NOT NULL UNIQUE REFERENCES tickets(id),
    token           TEXT NOT NULL UNIQUE,
    sent_at         TEXT NOT NULL,
    responded_at    TEXT,
    overall         INTEGER CHECK (overall BETWEEN 1 AND 5),
    speed           INTEGER CHECK (speed BETWEEN 1 AND 5),
    communication   INTEGER CHECK (communication BETWEEN 1 AND 5),
    resolved_ok     INTEGER,
    comment         TEXT
);

CREATE TABLE IF NOT EXISTS improvement_actions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    source              TEXT NOT NULL,
    ticket_id           INTEGER,
    title               TEXT NOT NULL,
    description         TEXT NOT NULL DEFAULT '',
    root_cause          TEXT,
    action_plan         TEXT,
    owner               TEXT NOT NULL,
    due_date            TEXT,
    status              TEXT NOT NULL DEFAULT 'open',
    effectiveness_note  TEXT,
    created_at          TEXT NOT NULL,
    closed_at           TEXT
);

CREATE TABLE IF NOT EXISTS kpi_targets (
    code        TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    target      REAL NOT NULL,
    direction   TEXT NOT NULL CHECK (direction IN ('min', 'max')),
    unit        TEXT NOT NULL
);
"""

DEFAULT_SLA_POLICIES = [
    ("P1", 15, 240, "Kritik: iş tamamen durmuş, çok sayıda kullanıcı etkileniyor"),
    ("P2", 30, 480, "Yüksek: önemli bir hizmet ciddi şekilde etkilenmiş"),
    ("P3", 120, 1440, "Orta: tek kullanıcı veya geçici çözümü olan sorun"),
    ("P4", 480, 4320, "Düşük: bilgi talebi, küçük aksaklık"),
]

# direction = 'min' -> değer hedefin ÜSTÜNDE olmalı; 'max' -> ALTINDA olmalı
DEFAULT_KPI_TARGETS = [
    ("sla_response", "SLA ilk yanıt uyumu", 95.0, "min", "%"),
    ("sla_resolution", "SLA çözüm uyumu", 90.0, "min", "%"),
    ("mttr", "Ortalama çözüm süresi (MTTR)", 24.0, "max", "saat"),
    ("first_response", "Ortalama ilk yanıt süresi", 150.0, "max", "dk"),
    ("fcr", "İlk seviyede çözüm oranı (FCR)", 70.0, "min", "%"),
    ("reopen", "Yeniden açılma oranı", 5.0, "max", "%"),
    ("csat", "Müşteri memnuniyeti (CSAT)", 85.0, "min", "%"),
    ("csat_avg", "Ortalama memnuniyet puanı", 4.2, "min", "/5"),
    ("survey_rate", "Anket yanıt oranı", 30.0, "min", "%"),
    ("change_success", "Başarılı değişiklik oranı", 95.0, "min", "%"),
]


def connect(path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or config.DB_PATH, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM sla_policies").fetchone()[0] == 0:
        conn.executemany("INSERT INTO sla_policies VALUES (?, ?, ?, ?)", DEFAULT_SLA_POLICIES)
    if conn.execute("SELECT COUNT(*) FROM kpi_targets").fetchone()[0] == 0:
        conn.executemany("INSERT INTO kpi_targets VALUES (?, ?, ?, ?, ?)", DEFAULT_KPI_TARGETS)
    conn.commit()
