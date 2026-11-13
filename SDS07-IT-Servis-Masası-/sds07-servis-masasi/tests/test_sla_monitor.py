"""SLA izleme ve eskalasyon mekanizması entegrasyon testleri."""

from app import config
from app.services import notify, sla_monitor, tickets
from tests.helpers import T0, DbTestCase, minutes


class SlaMonitorTests(DbTestCase):
    def kinds(self):
        return [n["kind"] for n in notify.list_notifications(self.conn, 100)]

    def test_warning_then_breach_then_escalation(self):
        tid = self.make_ticket("P2")
        tickets.assign(self.conn, tid, "Ayşe", 1, now=T0 + minutes(5))

        s = sla_monitor.run_sla_check(self.conn, T0 + minutes(370))  # %77
        self.assertEqual(s["warning"], 1)
        self.assertIn("sla_warning", self.kinds())

        s = sla_monitor.run_sla_check(self.conn, T0 + minutes(490))  # %102
        self.assertEqual((s["breach"], s["escalation"]), (1, 1))
        t = self.get(tid)
        self.assertEqual((t["resolution_breached"], t["escalation_level"]), (1, 1))
        esc = [n for n in notify.list_notifications(self.conn, 100) if n["kind"] == "escalation"]
        self.assertEqual(esc[0]["recipient"], config.ESCALATION_CONTACTS[1])

        sla_monitor.run_sla_check(self.conn, T0 + minutes(970))  # %202
        self.assertEqual(self.get(tid)["escalation_level"], 3)

    def test_check_is_idempotent(self):
        self.make_ticket("P2")
        sla_monitor.run_sla_check(self.conn, T0 + minutes(500))
        before = len(notify.list_notifications(self.conn, 100))
        s = sla_monitor.run_sla_check(self.conn, T0 + minutes(501))
        self.assertEqual((s["warning"], s["breach"], s["escalation"]), (0, 0, 0))
        self.assertEqual(len(notify.list_notifications(self.conn, 100)), before)

    def test_high_priority_breach_opens_improvement_action(self):
        tid = self.make_ticket("P1")
        sla_monitor.run_sla_check(self.conn, T0 + minutes(300))
        row = self.conn.execute("SELECT * FROM improvement_actions WHERE ticket_id = ?", (tid,)).fetchone()
        self.assertEqual(row["source"], "sla_breach")

    def test_low_priority_breach_does_not_open_action(self):
        self.make_ticket("P4")
        sla_monitor.run_sla_check(self.conn, T0 + minutes(5000))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM improvement_actions").fetchone()[0], 0)

    def test_on_hold_ticket_not_escalated(self):
        tid = self.make_ticket("P2")
        tickets.change_status(self.conn, tid, "in_progress", now=T0)
        tickets.change_status(self.conn, tid, "on_hold", note="bekleme", now=T0 + minutes(10))
        s = sla_monitor.run_sla_check(self.conn, T0 + minutes(2000))
        self.assertEqual(s["checked"], 0)
        self.assertEqual(self.get(tid)["escalation_level"], 0)

    def test_escalations_are_audited(self):
        tid = self.make_ticket("P2")
        sla_monitor.run_sla_check(self.conn, T0 + minutes(500))
        actions = [a["action"] for a in notify.audit_trail(self.conn, tid)]
        self.assertIn("sla_breach", actions)
        self.assertIn("sla_escalation", actions)

    def test_at_risk_list(self):
        a = self.make_ticket("P2")
        b = self.make_ticket("P4")
        tickets.assign(self.conn, b, "Ayşe", 1, now=T0 + minutes(10))  # P4 yanıtlandı, çözüm süresi bol
        risky = sla_monitor.at_risk(self.conn, T0 + minutes(400))
        self.assertEqual([r["id"] for r in risky], [a])
