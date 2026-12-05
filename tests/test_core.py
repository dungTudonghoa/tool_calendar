"""Run: python -m unittest discover -s tests -v"""
import unittest
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from tool_calendar.core import (
    BEGIN, END, Goal, TIME_ZONE, busy_periods, merge_description,
    plan_day, proposal_for, smart_steps, todo_description, valid_todo_description,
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

    def test_description_short_kq_and_four_bullets(self):
        description = todo_description(proposal_for(self.goal, self.start))
        self.assertTrue(description.startswith("Kq: 01 báo cáo 5 trang\nTodo:\n- "))
        self.assertEqual(len(description.splitlines()), 6)
        self.assertEqual(description.count("\n- "), 4)
        self.assertNotIn("TOOL_CALENDAR", description)
        self.assertNotIn("tool_calendar_goal_id=", description)
        self.assertNotIn("Hạn chót", description)
        self.assertTrue(valid_todo_description(description))

    def test_invalid_short_format_rejected(self):
        self.assertFalse(valid_todo_description("Kq: result\nTodo:\n- one"))
        self.assertFalse(valid_todo_description("Kq: result\nTodo:\n- a\n- b\n- c\n- "))
        self.assertTrue(valid_todo_description("Kq: Result\nTodo:\n- a\n- b\n- c\n- d"))

    def test_merge_preserves_other_notes(self):
        old = "Họp nhóm\n\n" + BEGIN + "\nold\n" + END + "\n\nTài liệu liên quan"
        new = todo_description(proposal_for(self.goal, self.start))
        merged = merge_description(old, new)
        self.assertIn("Họp nhóm", merged)
        self.assertIn("Tài liệu liên quan", merged)
        self.assertNotIn(BEGIN, merged)
        self.assertNotIn(END, merged)
        self.assertEqual(merged.count("\n- "), 4)
        self.assertNotIn("old", merged)

    def test_short_todos_replaced_not_duplicated(self):
        short = todo_description(proposal_for(self.goal, self.start))
        previous = "Ghi chú riêng\n\n" + short
        changed = short.replace("- Chốt nội dung và đầu ra cần làm", "- Dựng slide và ví dụ")
        merged = merge_description(previous, changed)
        self.assertEqual(merged, "Ghi chú riêng\n\n" + changed)
        self.assertEqual(merge_description(merged, changed), merged)

    def test_reediting_legacy_todos_preserves_notes_before_and_after(self):
        short = todo_description(proposal_for(self.goal, self.start))
        original = "Ghi chú trước\n\n" + BEGIN + "\nlegacy todo\n" + END + "\n\nTài liệu sau"
        migrated = merge_description(original, short)
        revised = short.replace("- Chốt nội dung và đầu ra cần làm", "- Chốt yêu cầu")
        updated = merge_description(migrated, revised)
        self.assertIn("Ghi chú trước", updated)
        self.assertIn("Tài liệu sau", updated)
        self.assertEqual(updated.count("Kq:"), 1)
        self.assertIn("- Chốt yêu cầu", updated)

    def test_unrelated_notes_not_deleted_when_adding_todos(self):
        short = todo_description(proposal_for(self.goal, self.start))
        self.assertEqual(merge_description("Ghi chú cá nhân", short),
                         "Ghi chú cá nhân\n\n" + short)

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
