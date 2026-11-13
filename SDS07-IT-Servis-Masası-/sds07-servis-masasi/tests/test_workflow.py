import unittest

from app.models import Priority, Status, priority_from
from app.workflow import WorkflowError, allowed_transitions, validate_transition


def ticket(**kw):
    base = {"ticket_type": "incident", "status": "new", "change_type": None, "resolution_note": None}
    base.update(kw)
    return base


class PriorityMatrixTests(unittest.TestCase):
    def test_matrix(self):
        self.assertEqual(priority_from(1, 1), Priority.P1)
        self.assertEqual(priority_from(1, 2), Priority.P2)
        self.assertEqual(priority_from(2, 2), Priority.P3)
        self.assertEqual(priority_from(1, 3), Priority.P3)
        self.assertEqual(priority_from(3, 2), Priority.P4)
        self.assertEqual(priority_from(3, 3), Priority.P4)


class IncidentFlowTests(unittest.TestCase):
    def test_new_incident_transitions(self):
        self.assertEqual(allowed_transitions("incident", "new"),
                         [Status.ASSIGNED, Status.IN_PROGRESS, Status.CANCELLED])

    def test_closed_is_final(self):
        self.assertEqual(allowed_transitions("incident", "closed"), [])

    def test_cannot_skip_to_closed(self):
        with self.assertRaises(WorkflowError):
            validate_transition(ticket(), "closed")

    def test_resolve_requires_note(self):
        with self.assertRaises(WorkflowError):
            validate_transition(ticket(status="in_progress"), "resolved")
        validate_transition(ticket(status="in_progress"), "resolved", note="Kablo değiştirildi")

    def test_cancel_and_hold_require_reason(self):
        with self.assertRaises(WorkflowError):
            validate_transition(ticket(), "cancelled")
        with self.assertRaises(WorkflowError):
            validate_transition(ticket(status="in_progress"), "on_hold")

    def test_reopen_allowed_from_resolved(self):
        validate_transition(ticket(status="resolved"), "in_progress")


class ChangeFlowTests(unittest.TestCase):
    def test_normal_change_needs_approval_step(self):
        t = ticket(ticket_type="change", change_type="normal")
        self.assertNotIn(Status.APPROVED, allowed_transitions("change", "new", "normal"))
        with self.assertRaises(WorkflowError):
            validate_transition(t, "approved")

    def test_standard_change_is_pre_approved(self):
        t = ticket(ticket_type="change", change_type="standard")
        self.assertIn(Status.APPROVED, allowed_transitions("change", "new", "standard"))
        validate_transition(t, "approved")  # onaylayan gerekmez

    def test_approval_requires_approver(self):
        t = ticket(ticket_type="change", change_type="normal", status="pending_approval")
        with self.assertRaises(WorkflowError):
            validate_transition(t, "approved")
        validate_transition(t, "approved", approver="CAB")

    def test_rejection_requires_reason(self):
        t = ticket(ticket_type="change", change_type="normal", status="pending_approval")
        with self.assertRaises(WorkflowError):
            validate_transition(t, "rejected", approver="CAB")

    def test_change_resolution_requires_outcome(self):
        t = ticket(ticket_type="change", change_type="normal", status="in_progress")
        with self.assertRaises(WorkflowError):
            validate_transition(t, "resolved", note="Uygulandı")
        validate_transition(t, "resolved", note="Uygulandı", change_outcome="successful")
