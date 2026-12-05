"""Fake Google Calendar service tests; no token or network required."""
import unittest
from datetime import datetime
from unittest.mock import patch

from tool_calendar.core import Goal, TIME_ZONE, proposal_for, todo_description
from tool_calendar.google_calendar import create_proposal, enrich_existing_event


class FakeRequest:
    def __init__(self, payload):
        self.payload = payload

    def execute(self):
        return self.payload


class FakeEvents:
    def __init__(self, event):
        self.event = event
        self.last_body = None

    def get(self, **kwargs):
        return FakeRequest(self.event)

    def patch(self, **kwargs):
        self.last_body = kwargs["body"]
        return FakeRequest({**self.event, **self.last_body})

    def insert(self, **kwargs):
        self.last_body = kwargs["body"]
        return FakeRequest({"id": "new-event", **self.last_body})


class FakeService:
    def __init__(self, event=None):
        self.adapter = FakeEvents(event or {})

    def events(self):
        return self.adapter


class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.p = proposal_for(
            Goal("x", "Chuẩn bị slide", "Bộ 10 slide", 100),
            datetime(2026, 12, 7, 9, 0, tzinfo=TIME_ZONE),
        )

    @patch("tool_calendar.google_calendar.list_events", return_value=[])
    def test_insert_contains_smart_description(self, mocked):
        service = FakeService()
        result = create_proposal(service, "tasks", self.p)
        self.assertEqual(result["id"], "new-event")
        self.assertTrue(result["description"].startswith("Kq:"))
        self.assertEqual(result["description"].count("\n- "), 4)
        self.assertEqual(result["extendedProperties"]["private"]["tool_calendar_goal_id"], "x")

    @patch("tool_calendar.google_calendar.list_events")
    def test_duplicate_not_inserted(self, mocked):
        mocked.return_value = [{"description": "tool_calendar_goal_id=x"}]
        with self.assertRaises(ValueError):
            create_proposal(FakeService(), "tasks", self.p)

    def test_enrich_preserves_other_fields(self):
        service = FakeService({"id": "abc", "summary": "Original", "description": "Ghi chú cá nhân"})
        result = enrich_existing_event(
            service, "tasks", "abc",
            todo_description(self.p), expected_description="Ghi chú cá nhân",
        )
        self.assertIn("Ghi chú cá nhân", result["description"])
        self.assertIn("Kq: Bộ 10 slide", result["description"])
        self.assertIn("Todo:", result["description"])
        self.assertEqual(result["description"].count("\n- "), 4)
        self.assertEqual(service.adapter.last_body.keys(), {"description"})

    def test_existing_event_title_edit_preserves_other_fields(self):
        service = FakeService({"id": "abc", "summary": "Old", "description": "Private note",
                               "location": "Classroom"})
        result = enrich_existing_event(service, "tasks", "abc", todo_description(self.p),
                                       expected_description="Private note", title="New",
                                       expected_title="Old")
        self.assertEqual(service.adapter.last_body["summary"], "New")
        self.assertEqual(service.adapter.last_body.keys(), {"description", "summary"})
        self.assertEqual(result["location"], "Classroom")
        self.assertEqual(result["summary"], "New")

    def test_existing_event_stale_title_cannot_overwrite(self):
        service = FakeService({"id": "abc", "summary": "Changed externally", "description": "Note"})
        with self.assertRaisesRegex(ValueError, "Tên sự kiện đã thay đổi"):
            enrich_existing_event(service, "tasks", "abc", todo_description(self.p),
                                  expected_description="Note", title="New", expected_title="Old")
        self.assertIsNone(service.adapter.last_body)

    def test_concurrent_edit_rejected(self):
        service = FakeService({"description": "đã sửa"})
        with self.assertRaises(ValueError):
            enrich_existing_event(service, "tasks", "a", todo_description(self.p), "bản cũ")


if __name__ == "__main__":
    unittest.main()
