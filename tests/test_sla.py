"""SLA motorunun saf fonksiyon testleri."""

import unittest

from app import clock, sla
from tests.helpers import T0, minutes


def ticket(**kw):
    base = {
        "id": 1, "status": "assigned", "priority": "P2", "created_at": clock.to_iso(T0),
        "first_response_at": None, "response_target_min": 30, "resolution_target_min": 480,
        "paused_seconds": 0, "hold_started_at": None, "response_warned": 0, "resolution_warned": 0,
        "response_breached": 0, "resolution_breached": 0, "escalation_level": 0,
    }
    base.update(kw)
    return base


class DueDateTests(unittest.TestCase):
    def test_due_dates(self):
        r, s = sla.due_dates(T0, 30, 480)
        self.assertEqual(r, T0 + minutes(30))
        self.assertEqual(s, T0 + minutes(480))

    def test_due_dates_shift_with_pause(self):
        r, s = sla.due_dates(T0, 30, 480, paused_seconds=3600)
        self.assertEqual(s, T0 + minutes(540))

    def test_effective_elapsed_excludes_hold(self):
        e = sla.effective_elapsed(T0, T0 + minutes(100), paused_seconds=600, hold_started=T0 + minutes(80))
        self.assertEqual(e, (100 - 10 - 20) * 60)


class EvaluateTests(unittest.TestCase):
    def test_nothing_before_warning_threshold(self):
        ev = sla.evaluate_ticket(ticket(), T0 + minutes(10))
        self.assertEqual(ev.events, [])
        self.assertEqual(ev.updates, {})

    def test_response_warning_at_75_percent(self):
        ev = sla.evaluate_ticket(ticket(), T0 + minutes(23))
        self.assertEqual([(e.kind, e.metric) for e in ev.events], [("warning", "response")])
        self.assertEqual(ev.updates, {"response_warned": 1})

    def test_warning_not_repeated(self):
        ev = sla.evaluate_ticket(ticket(response_warned=1), T0 + minutes(25))
        self.assertEqual(ev.events, [])

    def test_response_breach_escalates_to_level_1(self):
        ev = sla.evaluate_ticket(ticket(), T0 + minutes(31))
        kinds = [(e.kind, e.metric) for e in ev.events]
        self.assertIn(("breach", "response"), kinds)
        self.assertIn(("escalation", None), kinds)
        self.assertEqual(ev.updates["escalation_level"], 1)
        self.assertEqual(ev.updates["response_breached"], 1)

    def test_responded_ticket_has_no_response_events(self):
        t = ticket(first_response_at=clock.to_iso(T0 + minutes(5)))
        ev = sla.evaluate_ticket(t, T0 + minutes(60))
        self.assertEqual(ev.events, [])

    def test_resolution_escalation_levels(self):
        responded = clock.to_iso(T0 + minutes(5))
        cases = [(360, 0), (480, 1), (720, 2), (960, 3)]  # %75, %100, %150, %200
        for elapsed, expected in cases:
            ev = sla.evaluate_ticket(ticket(first_response_at=responded), T0 + minutes(elapsed))
            self.assertEqual(ev.updates.get("escalation_level", 0), expected, elapsed)

    def test_escalation_never_decreases(self):
        t = ticket(first_response_at=clock.to_iso(T0), escalation_level=2, resolution_breached=1,
                   resolution_warned=1)
        ev = sla.evaluate_ticket(t, T0 + minutes(500))
        self.assertNotIn("escalation_level", ev.updates)

    def test_on_hold_and_resolved_are_ignored(self):
        for status in ("on_hold", "resolved", "closed", "cancelled"):
            ev = sla.evaluate_ticket(ticket(status=status), T0 + minutes(5000))
            self.assertEqual(ev.events, [], status)

    def test_paused_time_delays_breach(self):
        t = ticket(first_response_at=clock.to_iso(T0), paused_seconds=3 * 3600)
        ev = sla.evaluate_ticket(t, T0 + minutes(600))  # 10 saat geçti, 3 saati beklemede -> 7 saat
        self.assertEqual([e.kind for e in ev.events], ["warning"])


class SlaStateTests(unittest.TestCase):
    def test_states(self):
        responded = clock.to_iso(T0)
        self.assertEqual(sla.sla_state(ticket(first_response_at=responded), T0 + minutes(60))["state"], "ok")
        self.assertEqual(sla.sla_state(ticket(first_response_at=responded), T0 + minutes(400))["state"], "warning")
        self.assertEqual(sla.sla_state(ticket(first_response_at=responded), T0 + minutes(500))["state"], "breached")
        self.assertEqual(sla.sla_state(ticket(status="on_hold"), T0)["state"], "paused")
        self.assertEqual(sla.sla_state(ticket(status="closed"), T0)["state"], "met")
        self.assertEqual(sla.sla_state(ticket(status="closed", resolution_breached=1), T0)["state"], "breached")

    def test_unanswered_ticket_warns_on_response_clock(self):
        self.assertEqual(sla.sla_state(ticket(), T0 + minutes(25))["state"], "warning")
