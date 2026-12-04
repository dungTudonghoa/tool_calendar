"""Basic FastAPI API contract smoke tests (run with pytest)."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from tool_calendar.api import app

client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["timezone"] == "Asia/Ho_Chi_Minh"


def test_create_goal_and_list():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "goals.json"
        from tool_calendar.storage import load_goals as load, save_goals as save

        with (patch("tool_calendar.api.load_goals", side_effect=lambda: load(path)),
              patch("tool_calendar.api.save_goals", side_effect=lambda items: save(items, path))):
            posted = client.post("/api/goals", json={
                "title": "Soạn seminar", "outcome": "01 bộ slide",
                "estimated_minutes": 120, "priority": 4,
            })
            assert posted.status_code == 201, posted.text
            goal_id = posted.json()["id"]
            listed = client.get("/api/goals")
            assert len(listed.json()["items"]) == 1
            assert listed.json()["items"][0]["id"] == goal_id

            toggled = client.patch(f"/api/goals/{goal_id}", json={"active": False})
            assert toggled.status_code == 200
            assert toggled.json()["items"][0]["active"] is False

            deleted = client.delete(f"/api/goals/{goal_id}")
            assert deleted.status_code == 200
            assert client.get("/api/goals").json()["items"] == []


def test_plan_offline():
    from tool_calendar.core import Goal
    with (patch("tool_calendar.api.load_goals", return_value=[
        Goal("abc", "Chuẩn bị", "01 file", 60, 4)
    ]),
          patch("tool_calendar.api.get_service", side_effect=RuntimeError("offline"))):
        result = client.post("/api/plan", json={
            "day": "2099-12-07", "start_hour": 8,
            "end_hour": 18, "max_goals": 3,
        })
        assert result.status_code == 200, result.text
        assert result.json()["calendar_connected"] is False
        assert len(result.json()["items"]) == 1
        assert len(result.json()["items"][0]["steps"]) == 4


def test_calendar_write_needs_oauth():
    with patch("tool_calendar.api.get_service", side_effect=RuntimeError("offline")):
        result = client.post("/api/calendar/events", json={
            "calendar_id": "primary", "goal_id": "a1",
            "start": "2099-12-07T09:00:00+07:00",
            "description": "text",
        })
        assert result.status_code == 401


def test_sheets_status_is_read_only_and_does_not_assume_timer_active():
    with tempfile.TemporaryDirectory() as folder:
        state_path = Path(folder) / "sync.json"
        with (patch.dict("os.environ", {
            "TOOL_CALENDAR_SPREADSHEET_ID": "example_private_id",
            "TOOL_CALENDAR_SHEET_GID": "1646448437",
            "TOOL_CALENDAR_SYNC_STATE": str(state_path),
        })):
            result = client.get("/api/sheets/status")
            assert result.status_code == 200
            assert result.json()["configured"] is True
            assert result.json()["last_synced_date"] is None
            assert result.json()["sheet_url"].endswith("#gid=1646448437")
            state_path.write_text('{"last_synced_date": "2026-12-04"}', encoding="utf-8")
            assert client.get("/api/sheets/status").json()["last_synced_date"] == "2026-12-04"
