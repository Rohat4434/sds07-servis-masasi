"""REST API ve web formlarının uçtan uca testleri (FastAPI TestClient).

FastAPI kurulu değilse bu testler atlanır; CI ortamında her zaman çalışır.
"""

import importlib.util
import os
import tempfile
import unittest

ADMIN = ("admin", "sds07-admin")  # config.py'deki demo varsayılanları

HAS_FASTAPI = importlib.util.find_spec("fastapi") is not None and importlib.util.find_spec("httpx") is not None


@unittest.skipUnless(HAS_FASTAPI, "fastapi/httpx kurulu değil")
class ApiTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient

        from app.main import create_app
        fd, self.db_path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.client = TestClient(create_app(self.db_path, sla_interval=0))
        self.client.__enter__()  # lifespan: şema oluşturulur

    def tearDown(self):
        self.client.__exit__(None, None, None)
        os.remove(self.db_path)

    def create(self, **extra):
        body = {"title": "Yazıcı çalışmıyor", "requester_name": "Ali Vural",
                "requester_email": "ali@kurum.local", "impact": 2, "urgency": 1}
        body.update(extra)
        return self.client.post("/api/tickets", json=body)

    def test_health(self):
        self.assertEqual(self.client.get("/api/health").json()["status"], "ok")

    def test_create_and_get_ticket(self):
        r = self.create()
        self.assertEqual(r.status_code, 201)
        tid = r.json()["id"]
        self.assertEqual(r.json()["priority"], "P2")
        detail = self.client.get(f"/api/tickets/{tid}").json()
        self.assertEqual(detail["sla"]["state"], "ok")

    def test_validation_error(self):
        self.assertEqual(self.create(requester_email="gecersiz").status_code, 422)
        self.assertEqual(self.create(ticket_type="change", change_type="normal").status_code, 422)

    def test_workflow_error_returns_409(self):
        tid = self.create().json()["id"]
        r = self.client.post(f"/api/tickets/{tid}/status", json={"status": "closed"})
        self.assertEqual(r.status_code, 409)

    def test_not_found(self):
        self.assertEqual(self.client.get("/api/tickets/999").status_code, 404)

    def test_full_lifecycle_with_survey(self):
        tid = self.create().json()["id"]
        self.client.post(f"/api/tickets/{tid}/assign", json={"assignee": "Ayşe", "support_level": 1})
        self.client.post(f"/api/tickets/{tid}/status", json={"status": "in_progress"})
        r = self.client.post(f"/api/tickets/{tid}/status", json={"status": "resolved", "note": "Toner değişti"})
        self.assertEqual(r.json()["status"], "resolved")
        self.client.post(f"/api/tickets/{tid}/status", json={"status": "closed"})
        token = [n for n in self.client.get("/api/notifications").json() if n["kind"] == "survey"][0][
            "message"].rsplit("/", 1)[-1]
        r = self.client.post(f"/api/surveys/{token}", json={"overall": 1, "speed": 1, "communication": 2,
                                                             "resolved_ok": False})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(self.client.get("/api/improvements").json()), 1)
        audit = self.client.get(f"/api/tickets/{tid}/audit").json()
        self.assertGreaterEqual(len(audit), 4)

    def test_kpi_endpoints(self):
        self.create()
        k = self.client.get("/api/kpi?days=7").json()
        self.assertEqual(len(k["metrics"]), 10)
        self.assertEqual(len(self.client.get("/api/kpi/trend?months=3").json()), 3)

    def test_sla_policy_update_validation(self):
        r = self.client.put("/api/sla/policies/P3", json={"response_minutes": 100, "resolution_minutes": 50},
                            auth=ADMIN)
        self.assertEqual(r.status_code, 422)
        r = self.client.put("/api/sla/policies/P3", json={"response_minutes": 60, "resolution_minutes": 600},
                            auth=ADMIN)
        self.assertEqual(r.json()["resolution_minutes"], 600)

    def test_settings_require_admin(self):
        body = {"response_minutes": 60, "resolution_minutes": 600}
        self.assertEqual(self.client.get("/settings").status_code, 401)
        self.assertEqual(self.client.put("/api/sla/policies/P3", json=body).status_code, 401)
        self.assertEqual(self.client.put("/api/sla/policies/P3", json=body, auth=("admin", "yanlis")).status_code,
                         401)
        r = self.client.post("/settings/kpi/csat", data={"target": "50"}, follow_redirects=False)
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.get("/settings", auth=ADMIN).status_code, 200)

    def test_settings_changes_are_audited_with_admin_name(self):
        r = self.client.post("/settings/kpi/csat", data={"target": "85"}, auth=ADMIN, follow_redirects=False)
        self.assertIn("msg=", r.headers["location"])
        self.client.put("/api/sla/policies/P2", json={"response_minutes": 30, "resolution_minutes": 480},
                        auth=ADMIN)
        from app import db
        from app.services import notify
        conn = db.connect(self.db_path)
        try:
            trail = notify.audit_trail(conn)
        finally:
            conn.close()
        self.assertEqual([t["action"] for t in trail[:2]], ["sla_policy_changed", "kpi_target_changed"])
        self.assertTrue(all(t["actor"] == ADMIN[0] for t in trail[:2]))

    def test_chart_library_is_served_locally(self):
        self.assertIn('src="/static/vendor/chart.umd.min.js"', self.client.get("/dashboard").text)
        r = self.client.get("/static/vendor/chart.umd.min.js")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Chart.js", r.text[:200])

    def test_unknown_kpi_target_is_rejected(self):
        r = self.client.post("/settings/kpi/yok", data={"target": "10"}, auth=ADMIN, follow_redirects=False)
        self.assertIn("err=", r.headers["location"])

    def test_sla_check_endpoint(self):
        self.create()
        self.assertEqual(self.client.post("/api/sla/check").json()["checked"], 1)

    def test_web_pages(self):
        tid = self.create().json()["id"]
        for path in ("/dashboard", "/tickets", "/tickets/new", f"/tickets/{tid}", "/improvements", "/surveys"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        self.assertEqual(self.client.get("/settings", auth=ADMIN).status_code, 200)

    def test_web_forms(self):
        r = self.client.post("/tickets/new", data={"title": "Form talebi", "requester_name": "Elif",
                                                   "requester_email": "elif@kurum.local", "impact": "3",
                                                   "urgency": "3"}, follow_redirects=False)
        self.assertEqual(r.status_code, 303)
        tid = int(r.headers["location"].split("?")[0].rsplit("/", 1)[-1])
        r = self.client.post(f"/tickets/{tid}/status", data={"status": "closed"}, follow_redirects=False)
        self.assertIn("err=", r.headers["location"])
        r = self.client.post(f"/tickets/{tid}/assign", data={"assignee": "Ayşe", "support_level": "1"},
                             follow_redirects=False)
        self.assertIn("msg=", r.headers["location"])
        r = self.client.post("/tickets/new", data={"title": "x"})
        self.assertEqual(r.status_code, 422)
