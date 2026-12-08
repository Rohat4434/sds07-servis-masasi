"""Memnuniyet anketi ve düzeltici faaliyet (DÖF) testleri."""

from pydantic import ValidationError

from app.models import ImprovementCreate, SurveyResponse
from app.services import improvements, surveys, tickets
from app.workflow import WorkflowError
from tests.helpers import T0, DbTestCase, minutes


class SurveyTests(DbTestCase):
    def closed_ticket(self):
        tid = self.make_ticket()
        tickets.change_status(self.conn, tid, "in_progress", now=T0)
        tickets.change_status(self.conn, tid, "resolved", note="ok", now=T0 + minutes(30))
        tickets.change_status(self.conn, tid, "closed", now=T0 + minutes(60))
        token = self.conn.execute("SELECT token FROM surveys WHERE ticket_id = ?", (tid,)).fetchone()[0]
        return tid, token

    def answer(self, overall=5, resolved_ok=True):
        return SurveyResponse(overall=overall, speed=4, communication=4, resolved_ok=resolved_ok, comment="test")

    def test_submit_survey(self):
        tid, token = self.closed_ticket()
        result = surveys.submit(self.conn, token, self.answer(5), now=T0 + minutes(120))
        self.assertEqual(result["overall"], 5)
        self.assertIsNotNone(result["responded_at"])

    def test_survey_can_be_answered_once(self):
        _, token = self.closed_ticket()
        surveys.submit(self.conn, token, self.answer(5))
        with self.assertRaises(WorkflowError):
            surveys.submit(self.conn, token, self.answer(4))

    def test_score_range_validated(self):
        with self.assertRaises(ValidationError):
            SurveyResponse(overall=6, speed=1, communication=1, resolved_ok=True)
        with self.assertRaises(ValidationError):
            SurveyResponse(overall=0, speed=1, communication=1, resolved_ok=True)

    def test_unknown_token(self):
        with self.assertRaises(LookupError):
            surveys.get_by_token(self.conn, "yok")

    def test_low_score_opens_improvement_action(self):
        tid, token = self.closed_ticket()
        surveys.submit(self.conn, token, self.answer(2))
        items = improvements.list_all(self.conn)
        self.assertEqual(len(items), 1)
        self.assertEqual((items[0]["source"], items[0]["ticket_id"]), ("survey", tid))

    def test_unresolved_answer_opens_improvement_action(self):
        _, token = self.closed_ticket()
        surveys.submit(self.conn, token, self.answer(4, resolved_ok=False))
        self.assertEqual(len(improvements.list_all(self.conn)), 1)

    def test_good_score_does_not_open_action(self):
        _, token = self.closed_ticket()
        surveys.submit(self.conn, token, self.answer(4))
        self.assertEqual(improvements.list_all(self.conn), [])


class ImprovementTests(DbTestCase):
    def new_item(self):
        return improvements.create(self.conn, ImprovementCreate(title="Bilgi bankası eksik", owner="Kalite"),
                                   now=T0)

    def test_pdca_flow(self):
        iid = self.new_item()
        improvements.update_status(self.conn, iid, "in_progress", root_cause="Eğitim eksik",
                                   action_plan="Eğitim ver", now=T0)
        improvements.update_status(self.conn, iid, "done", now=T0 + minutes(60))
        item = improvements.update_status(self.conn, iid, "verified", effectiveness_note="Tekrar etmedi",
                                          now=T0 + minutes(120))
        self.assertEqual(item["status"], "verified")
        self.assertIsNotNone(item["closed_at"])

    def test_root_cause_required_before_action(self):
        iid = self.new_item()
        with self.assertRaises(WorkflowError):
            improvements.update_status(self.conn, iid, "in_progress")

    def test_effectiveness_note_required_to_verify(self):
        iid = self.new_item()
        improvements.update_status(self.conn, iid, "in_progress", root_cause="a", action_plan="b")
        improvements.update_status(self.conn, iid, "done")
        with self.assertRaises(WorkflowError):
            improvements.update_status(self.conn, iid, "verified")

    def test_cannot_skip_steps(self):
        iid = self.new_item()
        with self.assertRaises(WorkflowError):
            improvements.update_status(self.conn, iid, "verified", effectiveness_note="x")

    def test_auto_action_not_duplicated(self):
        tid = self.make_ticket()
        first = improvements.create_auto(self.conn, "survey", tid, "Analiz", "Açıklama", now=T0)
        second = improvements.create_auto(self.conn, "survey", tid, "Analiz", "Açıklama", now=T0)
        self.assertIsNotNone(first)
        self.assertIsNone(second)
