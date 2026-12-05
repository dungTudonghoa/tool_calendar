"""Basic FastAPI API contract smoke tests (run with pytest)."""
import tempfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from tool_calendar.api import app

client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})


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


def test_calendar_to_sheet_sync_writes_only_after_explicit_request():
    with (patch("tool_calendar.api.connected_service", return_value="calendar"),
          patch("tool_calendar.api.get_sheets_service", return_value="sheets"),
          patch("tool_calendar.api.resolve_task_calendar_ids", return_value=["Tasks"]),
          patch("tool_calendar.api.sync_day", return_value={
              "day": "2026-12-03", "source_events": 3, "new_rows": 2,
              "applied": True,
          }) as sync):
        response = client.post("/api/sheets/sync", json={"day": "2026-12-03"})
    assert response.status_code == 200, response.text
    assert response.json()["new_rows"] == 2
    sync.assert_called_once_with("calendar", "sheets", ["Tasks"],
                                 __import__("datetime").date(2026, 12, 3), apply=True)


def test_calendar_to_sheet_rejects_future_and_outside_tab():
    with patch("tool_calendar.api.connected_service") as connected:
        invalid = client.post("/api/sheets/sync", json={"day": "2027-01-01"})
        future = client.post("/api/sheets/sync", json={"day": "2099-12-05"})
        assert invalid.status_code == 400
        assert future.status_code == 400
        connected.assert_not_called()


def test_calendar_to_sheet_does_not_write_if_google_is_disconnected():
    with (patch("tool_calendar.api.get_service", side_effect=RuntimeError("offline")),
          patch("tool_calendar.api.sync_day") as sync):
        response = client.post("/api/sheets/sync", json={"day": "2026-12-03"})
    assert response.status_code == 401
    sync.assert_not_called()


def test_mutation_rejected_without_csrf_header():
    response = TestClient(app).post("/api/goals", json={
        "title": "Không được thêm", "outcome": "Thử nghiệm",
    })
    assert response.status_code == 403


def test_mutation_rejected_from_untrusted_origin():
    response = client.post("/api/goals", json={
        "title": "Không được thêm", "outcome": "Thử nghiệm",
    }, headers={"Origin": "https://untrusted.example"})
    assert response.status_code == 403


def test_cross_site_fetch_metadata_rejected():
    response = client.post("/api/plan", json={"day": "2099-12-07"},
                           headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403


def test_mutation_requires_json_content_type():
    response = client.post("/api/goals", content="title=test",
                           headers={"Content-Type": "text/plain"})
    assert response.status_code == 415


def test_untrusted_host_rejected():
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_security_response_headers():
    result = client.get("/api/health")
    assert result.status_code == 200
    assert result.headers["x-content-type-options"] == "nosniff"
    assert result.headers["x-frame-options"] == "DENY"
    assert result.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in result.headers["content-security-policy"]
    assert result.headers["referrer-policy"] == "no-referrer"



def test_calendar_write_rejects_old_legacy_description():
    with patch("tool_calendar.api.get_service", return_value=object()):
        result = client.post("/api/calendar/events", json={
            "calendar_id": "tasks", "goal_id": "x",
            "start": "2099-12-07T09:00:00+07:00",
            "description": "[TOOL_CALENDAR:SMART:BEGIN]\nold\n[TOOL_CALENDAR:SMART:END]",
        })
        assert result.status_code in (400, 404)


def test_enrich_rejects_short_format_missing_bullets():
    with patch("tool_calendar.api.get_service", return_value=object()):
        result = client.post("/api/calendar/enrich", json={
            "calendar_id": "tasks", "event_id": "fake",
            "expected_description": "",
            "block": "Kq: demo\nTodo:\n- one",
        })
        assert result.status_code == 400



def test_approved_example_manual_endpoint_is_explicit_and_local():
    import json
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "examples.json"
        with patch.dict("os.environ", {"TOOL_CALENDAR_TODO_EXAMPLES": str(path)}):
            draft = "Kq: Bản slide\nTodo:\n- Chốt dàn ý\n- Gom hình\n- Dựng slide\n- Review"
            assert not path.exists()
            status = client.get("/api/suggestions/status")
            assert status.json()["approved_examples"] == 0
            saved = client.post("/api/suggestions/remember", json={
                "title": "Slide báo cáo", "description": draft
            })
            assert saved.status_code == 200, saved.text
            assert saved.json()["saved"] is True
            assert json.loads(path.read_text())["items"][0]["title"] == "Slide báo cáo"
            assert client.get("/api/suggestions/status").json()["approved_examples"] == 1



def test_preview_never_learns_without_approval():
    from tool_calendar.core import Goal
    with tempfile.TemporaryDirectory() as folder:
        memory = Path(folder) / "approved.json"
        with (
            patch.dict("os.environ", {"TOOL_CALENDAR_TODO_EXAMPLES": str(memory)}),
            patch("tool_calendar.api.load_goals", return_value=[
                Goal("demo", "Viết code Python", "API chạy được", 60)
            ]),
            patch("tool_calendar.api.get_service", side_effect=RuntimeError("offline")),
        ):
            result = client.post("/api/plan", json={
                "day": "2099-12-07", "start_hour": 8, "end_hour": 18,
            })
            assert result.status_code == 200, result.text
            assert not memory.exists()


def test_successful_calendar_patch_remembers_and_failed_patch_does_not():
    with tempfile.TemporaryDirectory() as folder:
        memory = Path(folder) / "approved.json"
        desc = "Kq: 01 bản demo\nTodo:\n- Phân tích\n- Thiết kế\n- Viết mã\n- Kiểm tra"
        payload = {
            "calendar_id": "fake", "event_id": "fake-event",
            "expected_description": "Lưu ý", "block": desc,
        }
        with (
            patch.dict("os.environ", {"TOOL_CALENDAR_TODO_EXAMPLES": str(memory)}),
            patch("tool_calendar.api.connected_service", return_value=object()),
            patch("tool_calendar.api.enrich_existing_event",
                  return_value={"summary": "Viết code Python", "htmlLink": "https://example.invalid/event"}),
        ):
            result = client.post("/api/calendar/enrich", json=payload)
            assert result.status_code == 200, result.text
            assert result.json()["learned"] is True
            assert memory.exists()
        memory.unlink()
        with (
            patch.dict("os.environ", {"TOOL_CALENDAR_TODO_EXAMPLES": str(memory)}),
            patch("tool_calendar.api.connected_service", return_value=object()),
            patch("tool_calendar.api.enrich_existing_event", side_effect=ValueError("stale")),
        ):
            result = client.post("/api/calendar/enrich", json=payload)
            assert result.status_code == 400
            assert not memory.exists()


def test_successful_new_calendar_event_remembers():
    from tool_calendar.core import Goal
    with tempfile.TemporaryDirectory() as folder:
        memory = Path(folder) / "approved.json"
        desc = "Kq: API hoạt động\nTodo:\n- Thiết kế\n- Viết code\n- Viết test\n- Chạy thử"
        with (
            patch.dict("os.environ", {"TOOL_CALENDAR_TODO_EXAMPLES": str(memory)}),
            patch("tool_calendar.api.connected_service", return_value=object()),
            patch("tool_calendar.api.load_goals", return_value=[
                Goal("demo", "Viết code Python API", "API hoạt động", 60)
            ]),
            patch("tool_calendar.api.events_from_calendars", return_value=[]),
            patch("tool_calendar.api.create_proposal",
                  return_value={"id": "new-event", "summary": "demo"}),
        ):
            result = client.post("/api/calendar/events", json={
                "calendar_id": "fake", "goal_id": "demo",
                "start": "2099-12-07T09:00:00+07:00",
                "description": desc, "busy_calendar_ids": [],
            })
            assert result.status_code == 201, result.text
            assert result.json()["learned"] is True
            assert memory.exists()
