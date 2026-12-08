"""KPI hesaplamalarının bilinen bir veri seti üzerinde doğrulanması."""

from datetime import timedelta

from app.models import SurveyResponse
from app.services import kpi, surveys, tickets
from tests.helpers import T0, DbTestCase, minutes


class KpiTests(DbTestCase):
    def setUp(self):
        super().setUp()
        c = self.conn
        # t1: zamanında yanıt + zamanında çözüm, L1'de çözüldü
        self.t1 = self.make_ticket("P2")
        tickets.assign(c, self.t1, "Ayşe", 1, now=T0 + minutes(5))
        tickets.change_status(c, self.t1, "resolved", note="ok", now=T0 + minutes(200))
        # t2: geç yanıt + geç çözüm
        self.t2 = self.make_ticket("P2")
        tickets.assign(c, self.t2, "Ayşe", 1, now=T0 + minutes(45))
        tickets.change_status(c, self.t2, "resolved", note="ok", now=T0 + minutes(500))
        # t3: bir kez yeniden açıldı
        self.t3 = self.make_ticket("P2")
        tickets.assign(c, self.t3, "Mehmet", 1, now=T0 + minutes(10))
        tickets.change_status(c, self.t3, "resolved", note="ok", now=T0 + minutes(100))
        tickets.change_status(c, self.t3, "in_progress", now=T0 + minutes(120))
        tickets.change_status(c, self.t3, "resolved", note="kalıcı", now=T0 + minutes(180))
        # t4: başarılı değişiklik, t5: başarısız değişiklik
        for tid_attr, outcome, done in (("t4", "successful", 240), ("t5", "failed", 300)):
            tid = self.make_ticket("P2", ticket_type="change")
            setattr(self, tid_attr, tid)
            tickets.change_status(c, tid, "pending_approval", now=T0 + minutes(5))
            tickets.change_status(c, tid, "approved", approver="CAB", now=T0 + minutes(20))
            tickets.change_status(c, tid, "in_progress", now=T0 + minutes(30))
            tickets.change_status(c, tid, "resolved", note="uygulandı", change_outcome=outcome, now=T0 + minutes(done))
        # Anketler: t1=5, t2=2, t3 yanıtsız
        for tid in (self.t1, self.t2, self.t3):
            tickets.change_status(c, tid, "closed", now=T0 + minutes(560))
        for tid, score in ((self.t1, 5), (self.t2, 2)):
            token = c.execute("SELECT token FROM surveys WHERE ticket_id = ?", (tid,)).fetchone()[0]
            surveys.submit(c, token, SurveyResponse(overall=score, speed=score, communication=score,
                                                    resolved_ok=True), now=T0 + minutes(600))
        self.result = kpi.compute_kpis(c, T0 - timedelta(days=1), T0 + timedelta(days=2))
        self.m = {x["code"]: x for x in self.result["metrics"]}

    def test_sla_compliance(self):
        self.assertEqual(self.m["sla_response"]["value"], 80.0)    # 4/5
        self.assertEqual(self.m["sla_resolution"]["value"], 80.0)  # 4/5

    def test_times(self):
        self.assertEqual(self.m["first_response"]["value"], 14.0)  # (5+45+10+5+5)/5 dk
        self.assertEqual(self.m["mttr"]["value"], 4.7)             # (3.33+8.33+3+4+5)/5 saat

    def test_fcr_and_reopen(self):
        self.assertEqual(self.m["fcr"]["value"], 66.7)    # 2/3 incident
        self.assertEqual(self.m["reopen"]["value"], 20.0)  # 1/5

    def test_satisfaction(self):
        self.assertEqual(self.m["csat"]["value"], 50.0)
        self.assertEqual(self.m["csat_avg"]["value"], 3.5)
        self.assertEqual(self.m["survey_rate"]["value"], 66.7)  # 2/3

    def test_change_success(self):
        self.assertEqual(self.m["change_success"]["value"], 50.0)

    def test_target_evaluation(self):
        self.assertEqual(self.m["sla_resolution"]["status"], "fail")  # hedef ≥ 90
        self.assertEqual(self.m["mttr"]["status"], "ok")              # hedef ≤ 24 saat
        self.assertEqual(self.m["reopen"]["status"], "fail")          # hedef ≤ 5
        self.assertEqual(self.result["targets_measured"], 10)

    def test_empty_period_has_no_values(self):
        empty = kpi.compute_kpis(self.conn, T0 + timedelta(days=30), T0 + timedelta(days=31))
        self.assertTrue(all(x["status"] == "na" for x in empty["metrics"]))

    def test_priority_breakdown(self):
        rows = {r["priority"]: r for r in kpi.priority_breakdown(self.conn, T0 - timedelta(days=1),
                                                                  T0 + timedelta(days=2))}
        self.assertEqual(rows["P2"]["resolved"], 5)
        self.assertEqual(rows["P1"]["compliance"], None)

    def test_monthly_trend_shape(self):
        trend = kpi.monthly_trend(self.conn, 3, now=T0)
        self.assertEqual([t["month"] for t in trend], ["2026-08", "2026-09", "2026-10"])
        self.assertEqual(trend[-1]["resolved"], 5)

    def test_month_arithmetic(self):
        start = kpi.month_start(T0.date())
        self.assertEqual(kpi.add_months(start, 3).strftime("%Y-%m"), "2027-01")
        self.assertEqual(kpi.add_months(start, -10).strftime("%Y-%m"), "2025-12")
