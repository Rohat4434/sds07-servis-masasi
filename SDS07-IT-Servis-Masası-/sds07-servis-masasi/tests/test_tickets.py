"""Talep yaşam döngüsü servis testleri (gerçek SQLite veritabanı ile)."""

from app import clock
from app.models import TicketCreate
from app.services import notify, tickets
from app.workflow import WorkflowError
from tests.helpers import T0, DbTestCase, minutes


class CreateTests(DbTestCase):
    def test_create_sets_sla_targets_from_policy(self):
        t = self.get(self.make_ticket("P1"))
        self.assertEqual(t["status"], "new")
        self.assertEqual(t["response_target_min"], 15)
        self.assertEqual(t["resolution_due_at"], clock.to_iso(T0 + minutes(240)))

    def test_priority_derived_from_matrix(self):
        tid = tickets.create_ticket(self.conn, TicketCreate(
            title="Sunucu çöktü", impact=1, urgency=1, requester_name="Ali", requester_email="a@k.local"), now=T0)
        self.assertEqual(self.get(tid)["priority"], "P1")

    def test_change_requires_rollback_plan(self):
        with self.assertRaises(ValueError):
            TicketCreate(ticket_type="change", title="Yama", change_type="normal",
                         requester_name="Ali", requester_email="a@k.local")

    def test_invalid_email_rejected(self):
        with self.assertRaises(ValueError):
            TicketCreate(title="Test", requester_name="Ali", requester_email="gecersiz")

    def test_creation_is_audited_and_requester_notified(self):
        tid = self.make_ticket()
        self.assertEqual(notify.audit_trail(self.conn, tid)[0]["action"], "created")
        self.assertEqual(notify.list_notifications(self.conn)[0]["recipient"], "test@kurum.local")


class LifecycleTests(DbTestCase):
    def test_assignment_counts_as_first_response(self):
        tid = self.make_ticket()
        tickets.assign(self.conn, tid, "Ayşe", 1, now=T0 + minutes(10))
        t = self.get(tid)
        self.assertEqual(t["status"], "assigned")
        self.assertEqual(t["first_response_at"], clock.to_iso(T0 + minutes(10)))
        self.assertEqual(t["response_breached"], 0)

    def test_late_first_response_marks_breach(self):
        tid = self.make_ticket("P2")
        tickets.assign(self.conn, tid, "Ayşe", 1, now=T0 + minutes(45))
        self.assertEqual(self.get(tid)["response_breached"], 1)

    def test_public_comment_counts_as_first_response(self):
        tid = self.make_ticket()
        tickets.add_comment(self.conn, tid, "Ayşe", "İnceliyoruz", now=T0 + minutes(5))
        self.assertIsNotNone(self.get(tid)["first_response_at"])

    def test_internal_note_does_not_count(self):
        tid = self.make_ticket()
        tickets.add_comment(self.conn, tid, "Ayşe", "iç not", is_public=False, now=T0 + minutes(5))
        self.assertIsNone(self.get(tid)["first_response_at"])

    def test_resolve_within_sla(self):
        tid = self.make_ticket("P2")
        tickets.change_status(self.conn, tid, "in_progress", now=T0 + minutes(5))
        tickets.change_status(self.conn, tid, "resolved", note="Çözüldü", now=T0 + minutes(200))
        t = self.get(tid)
        self.assertEqual(t["resolution_breached"], 0)
        self.assertEqual(t["resolution_note"], "Çözüldü")

    def test_late_resolution_marks_breach(self):
        tid = self.make_ticket("P2")
        tickets.change_status(self.conn, tid, "in_progress", now=T0 + minutes(5))
        tickets.change_status(self.conn, tid, "resolved", note="Çözüldü", now=T0 + minutes(500))
        self.assertEqual(self.get(tid)["resolution_breached"], 1)

    def test_hold_pauses_sla_clock(self):
        tid = self.make_ticket("P2")
        tickets.change_status(self.conn, tid, "in_progress", now=T0 + minutes(5))
        tickets.change_status(self.conn, tid, "on_hold", note="Kullanıcı yanıtı bekleniyor", now=T0 + minutes(60))
        tickets.change_status(self.conn, tid, "in_progress", now=T0 + minutes(180))
        t = self.get(tid)
        self.assertEqual(t["paused_seconds"], 120 * 60)
        self.assertEqual(t["resolution_due_at"], clock.to_iso(T0 + minutes(480 + 120)))
        tickets.change_status(self.conn, tid, "resolved", note="Tamam", now=T0 + minutes(550))
        self.assertEqual(self.get(tid)["resolution_breached"], 0)

    def test_reopen_increments_counter(self):
        tid = self.make_ticket()
        tickets.change_status(self.conn, tid, "in_progress", now=T0)
        tickets.change_status(self.conn, tid, "resolved", note="ok", now=T0 + minutes(30))
        tickets.change_status(self.conn, tid, "in_progress", now=T0 + minutes(60))
        t = self.get(tid)
        self.assertEqual(t["reopen_count"], 1)
        self.assertIsNone(t["resolved_at"])
        self.assertEqual(notify.audit_trail(self.conn, tid)[-1]["action"], "reopened")

    def test_close_creates_survey(self):
        tid = self.make_ticket()
        tickets.change_status(self.conn, tid, "in_progress", now=T0)
        tickets.change_status(self.conn, tid, "resolved", note="ok", now=T0 + minutes(30))
        tickets.change_status(self.conn, tid, "closed", now=T0 + minutes(60))
        row = self.conn.execute("SELECT * FROM surveys WHERE ticket_id = ?", (tid,)).fetchone()
        self.assertIsNotNone(row)

    def test_invalid_transition_rejected(self):
        tid = self.make_ticket()
        with self.assertRaises(WorkflowError):
            tickets.change_status(self.conn, tid, "closed", now=T0)

    def test_priority_change_recalculates_due_dates(self):
        tid = self.make_ticket("P3")
        tickets.change_priority(self.conn, tid, "P1", "Tüm kat etkileniyor", now=T0 + minutes(5))
        t = self.get(tid)
        self.assertEqual(t["priority"], "P1")
        self.assertEqual(t["resolution_due_at"], clock.to_iso(T0 + minutes(240)))
        self.assertIn("P3 -> P1", notify.audit_trail(self.conn, tid)[-1]["details"])

    def test_functional_escalation_audited(self):
        tid = self.make_ticket()
        tickets.assign(self.conn, tid, "Ayşe", 1, now=T0)
        tickets.assign(self.conn, tid, "Emre", 2, now=T0 + minutes(30))
        self.assertIn("fonksiyonel eskalasyon", notify.audit_trail(self.conn, tid)[-1]["details"])


class ChangeLifecycleTests(DbTestCase):
    def test_failed_change_opens_improvement_action(self):
        tid = self.make_ticket(ticket_type="change")
        tickets.change_status(self.conn, tid, "pending_approval", now=T0)
        tickets.change_status(self.conn, tid, "approved", approver="CAB", now=T0 + minutes(10))
        tickets.change_status(self.conn, tid, "in_progress", now=T0 + minutes(20))
        tickets.change_status(self.conn, tid, "resolved", note="Geri alındı", change_outcome="rolled_back",
                              now=T0 + minutes(60))
        row = self.conn.execute("SELECT * FROM improvement_actions WHERE ticket_id = ?", (tid,)).fetchone()
        self.assertEqual(row["source"], "change_failure")
        self.assertEqual(self.get(tid)["approver"], "CAB")

    def test_policy_update_is_audited(self):
        tickets.update_policy(self.conn, "P3", 60, 720, now=T0)
        self.assertEqual(tickets.get_policy(self.conn, "P3")["resolution_minutes"], 720)
        self.assertEqual(notify.audit_trail(self.conn)[0]["action"], "sla_policy_changed")
