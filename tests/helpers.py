import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from app import db
from app.models import TicketCreate
from app.services import tickets

T0 = datetime(2026, 10, 1, 9, 0, tzinfo=timezone.utc)


def minutes(n: float) -> timedelta:
    return timedelta(minutes=n)


class DbTestCase(unittest.TestCase):
    """Her test için boş, geçici bir SQLite veritabanı açar."""

    def setUp(self):
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.conn = db.connect(self.db_path)
        db.init_db(self.conn)

    def tearDown(self):
        self.conn.close()
        os.remove(self.db_path)

    def make_ticket(self, priority="P2", ticket_type="incident", at=T0, **extra) -> int:
        data = dict(ticket_type=ticket_type, title="Test talebi", priority=priority,
                    requester_name="Test Kullanıcı", requester_email="test@kurum.local")
        if ticket_type == "change":
            data.update(change_type="normal", rollback_plan="Yedekten dön")
        data.update(extra)
        return tickets.create_ticket(self.conn, TicketCreate(**data), now=at)

    def get(self, tid: int) -> dict:
        return tickets.get_ticket(self.conn, tid)
