"""Run: python -m unittest discover -s tests -v"""
import unittest
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from tool_calendar.core import (
    BEGIN, END, Goal, TIME_ZONE, busy_periods, merge_description,
    plan_day, proposal_for, smart_steps, todo_description,
)


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.day = date(2026, 12, 7)
        self.start = datetime(2026, 12, 7, 8, 0, tzinfo=TIME_ZONE)
        self.goal = Goal("a1", "Viết báo cáo", "01 báo cáo 5 trang", 120, 4)

    def test_exactly_four_steps_and_deadlines(self):
        steps = smart_steps(self.goal, self.start)
        self.assertEqual(len(steps), 4)
        self.assertEqual(sum(s.minutes for s in steps), 120)
        self.assertEqual(steps[-1].due, self.start + timedelta(minutes=120))
        self.assertTrue(all(s.deliverable and s.minutes >= 5 for s in steps))
        self.assertTrue(all(a.due < b.due for a, b in zip(steps, steps[1:])))

    def test_shortest_duration(self):
        goal = Goal("b", "Ôn tập", "01 đề", 20, 2)
        self.assertEqual([s.minutes for s in smart_steps(goal, self.start)], [5, 5, 5, 5])

    def test_four_ai_steps_required(self):
        with self.assertRaises(ValueError):
            smart_steps(self.goal, self.start, [("a", "b")])

    def test_description_four_checkboxes_and_smart(self):
        description = todo_description(proposal_for(self.goal, self.start))
        self.assertEqual(description.count("[ ]"), 4)
        self.assertIn("SMART", description)
        self.assertIn("tool_calendar_goal_id=a1", description)
        self.assertTrue(description.startswith(BEGIN))
        self.assertTrue(description.endswith(END))

    def test_merge_preserves_other_notes(self):
        old = "Họp nhóm\n\n" + BEGIN + "\nold\n" + END + "\n\nTài liệu liên quan"
        new = todo_description(proposal_for(self.goal, self.start))
        merged = merge_description(old, new)
        self.assertIn("Họp nhóm", merged)
        self.assertIn("Tài liệu liên quan", merged)
        self.assertEqual(merged.count(BEGIN), 1)
        self.assertNotIn("old", merged)

    def test_priority_and_busy_slot(self):
        busy = [{
            "start": {"dateTime": "2026-12-07T08:00:00+07:00"},
            "end": {"dateTime": "2026-12-07T09:30:00+07:00"},
            "summary": "Meeting",
        }]
        lower = Goal("low", "Việc phụ", "01 tệp", 60, 1)
        plans, _ = plan_day(
            [lower, self.goal], self.day, busy, now=self.start,
            start_hour=8, end_hour=14, max_goals=2,
        )
        self.assertEqual(plans[0].goal.id, "a1")
        self.assertEqual(plans[0].start.hour, 9)
        self.assertEqual(plans[0].start.minute, 30)
        self.assertGreaterEqual(plans[1].start, plans[0].end + timedelta(minutes=10))

    def test_idempotency_marker(self):
        existing = [{
            "start": {"dateTime": "2026-12-07T08:00:00+07:00"},
            "end": {"dateTime": "2026-12-07T09:00:00+07:00"},
            "description": "tool_calendar_goal_id=a1",
        }]
        plans, skipped = plan_day([self.goal], self.day, existing, now=self.start)
        self.assertFalse(plans)
        self.assertTrue(any("trùng" in item for item in skipped))

    def test_no_space(self):
        busy = [{
            "start": {"date": "2026-12-07"},
            "end": {"date": "2026-12-08"},
        }]
        plans, skipped = plan_day([self.goal], self.day, busy, now=self.start)
        self.assertEqual(plans, [])
        self.assertIn("không tìm được", skipped[0])

    def test_transparent_not_blocking(self):
        busy = [{
            "start": {"dateTime": "2026-12-07T08:00:00+07:00"},
            "end": {"dateTime": "2026-12-07T09:30:00+07:00"},
            "transparency": "transparent",
        }]
        self.assertFalse(busy_periods(busy))

    def test_past_hours_do_not_schedule(self):
        now = datetime(2026, 12, 7, 19, 0, tzinfo=TIME_ZONE)
        plans, skipped = plan_day([self.goal], self.day, [], now=now)
        self.assertFalse(plans)
        self.assertIn("Không còn", skipped[0])

    def test_invalid_goal(self):
        with self.assertRaises(ValueError):
            Goal("a", "", "outcome")
        with self.assertRaises(ValueError):
            Goal("a", "title", "outcome", 19)


if __name__ == "__main__":
    unittest.main()
