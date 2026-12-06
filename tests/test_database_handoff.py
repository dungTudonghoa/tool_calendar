"""Offline contracts: legacy migration, minimal context and human approval gate."""
from __future__ import annotations

import json
import os
import stat
import tempfile
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from tool_calendar.ai_drafts import apply_draft, edit_draft, list_drafts, stage_proposals
from tool_calendar.context_builder import build_context
from tool_calendar.data_pipeline import _day, _efficiency, refresh_calendar, refresh_sheet
from tool_calendar.database import connect, import_legacy_once
from tool_calendar.storage import load_goals, save_goals
from tool_calendar.core import Goal


@contextmanager
def isolated_data():
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        paths = {"TOOL_CALENDAR_DB_PATH": str(base / "private.sqlite3"),
                 "TOOL_CALENDAR_DATA": str(base / "old-goals.json"),
                 "TOOL_CALENDAR_TODO_EXAMPLES": str(base / "old-examples.json")}
        with patch.dict(os.environ, paths):
            yield base


def seed_calendar(day: date, cid="tasks", event_id="event1"):
    with connect() as conn:
        conn.execute("INSERT INTO calendar_snapshots VALUES(?,?,?)",
                     (cid, day.isoformat(), "2026-12-04T00:00:00Z"))
        conn.execute("""INSERT INTO calendar_events
        (calendar_id,day,event_id,title,description,start_at,end_at,
         all_day,source_updated_at,cached_at)
         VALUES(?,?,?,?,?,?,?,?,?,?)""",
         (cid, day.isoformat(), event_id, "Làm slide sản phẩm", "Ghi chú riêng",
          day.isoformat() + "T09:00:00+07:00",
          day.isoformat() + "T10:00:00+07:00", 0, None, "2026-12-04T00:00:00Z"))


def valid_existing(day):
    return {"kind": "existing", "calendar_id": "tasks", "event_id": "event1",
            "title": "Làm slide sản phẩm", "outcome": "10 slide hoàn chỉnh",
            "todos": ["Chốt dàn ý", "Gom hình", "Dựng slide", "Review"]}


def test_private_db_and_non_destructive_legacy_import():
    with isolated_data() as base:
        old = [{"id": "g1", "title": "Làm slide", "outcome": "10 slide",
                "estimated_minutes": 60, "priority": 3}]
        (base / "old-goals.json").write_text(json.dumps(old), encoding="utf-8")
        example = {"version": 1, "items": [{
            "title": "Thiết kế demo", "outcome": "Demo chạy", "category": "software",
            "steps": ["Phác thảo", "Viết mã", "Thử nghiệm", "Review"]}]}
        (base / "old-examples.json").write_text(
            json.dumps(example, ensure_ascii=False), encoding="utf-8")
        result = load_goals()
        assert len(result) == 1 and result[0].id == "g1"
        with connect() as db:
            assert db.execute("SELECT count(*) FROM approved_examples").fetchone()[0] == 1
            assert import_legacy_once(db)["goals"] == 0
        db_file = base / "private.sqlite3"
        assert stat.S_IMODE(db_file.stat().st_mode) == 0o600
        assert (base / "old-goals.json").exists()
        assert (base / "old-examples.json").exists()
        save_goals([Goal("g2", "Viết code", "API", 60)])
        assert [g.id for g in load_goals()] == ["g2"]
        assert json.loads((base / "old-goals.json").read_text()) == old


def test_sheet_efficiency_blank_is_unknown():
    assert _efficiency(None) is None
    assert _efficiency("") is None
    assert _efficiency("0%") == 0
    assert _efficiency("75%") == 0.75
    assert _efficiency(0.8) == 0.8
    assert _efficiency(80) is None
    assert _day(46360) is not None
    assert _day("03/12/2026") == "2026-12-03"


def test_context_bounded_without_raw_notes():
    with isolated_data():
        day = date(2026, 12, 5)
        seed_calendar(day)
        with connect() as db:
            db.execute("""INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                       ("fake", 1, 5, "2026-12-04", "Môn học", 60,
                        None, None, None, "private notes must never leak", "now"))
            db.execute("""INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                       ("fake", 1, 6, "2026-12-04", "Môn học", 100,
                        0.8, 80, 20, "another private note", "now"))
        context = build_context(day)
        assert len(context["tasks"]) == 1
        assert "09:00-10:00" not in context["free_slots_08_18"]
        assert context["sheet_history"]["assessed_rows"] == 1
        assert context["sheet_history"]["unassessed_rows"] == 1
        assert context["sheet_history"]["weighted_efficiency"] == 0.8
        assert "private notes" not in json.dumps(context)
        assert len(json.dumps(context, ensure_ascii=False).encode()) < 7000


def test_context_counts_daily_capacity_and_blocks_pending_draft_time():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        stage_proposals(day, [{
            "kind": "new", "calendar_id": "tasks", "title": "Học C++",
            "outcome": "Hoàn thành 1 bài tập C++",
            "start": "2099-12-05T11:00:00+07:00",
            "end": "2099-12-05T12:00:00+07:00",
            "todos": ["Chọn bài", "Đọc cú pháp", "Viết code", "Chạy kiểm tra"],
        }])
        context = build_context(day)
        assert context["daily_capacity"] == {
            "limit": 5, "calendar_tasks": 1,
            "pending_new_drafts": 1, "available_new_slots": 3,
        }
        assert context["pending_drafts"][0]["title"] == "Học C++"
        assert "10:00-11:00" in context["free_slots_08_18"]
        assert "11:00-12:00" not in context["free_slots_08_18"]
        assert "12:00-18:00" in context["free_slots_08_18"]



def test_staging_alone_never_writes_and_duplicate_apply_is_blocked():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        proposal_ids = stage_proposals(day, [valid_existing(day)])
        assert len(proposal_ids) == 1
        row = list_drafts(day)[0]
        assert row["description"].count("\n- ") == 4
        assert edit_draft(row["id"], row["description"].replace(
            "- Review", "- Review và kiểm tra"))
        with (
            patch("tool_calendar.ai_drafts.get_service", return_value=object()),
            patch("tool_calendar.ai_drafts._apply_existing",
                  return_value={"htmlLink": "https://example.invalid/test"}),
            patch("tool_calendar.ai_drafts.remember_approved", return_value=True),
        ):
            result = apply_draft(proposal_ids[0])
        assert result["applied"]
        assert list_drafts(day) == []
        with pytest.raises(ValueError):
            apply_draft(proposal_ids[0])


def test_bad_or_missing_calendar_snapshot_does_not_stage():
    with isolated_data():
        day = date(2099, 12, 5)
        with pytest.raises(ValueError):
            stage_proposals(day, [valid_existing(day)])
        seed_calendar(day)
        bad = valid_existing(day)
        bad["todos"] = ["only one"]
        with pytest.raises(ValueError):
            stage_proposals(day, [bad])
        assert list_drafts(day) == []


def test_new_draft_requires_valid_time_and_snapshot():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        item = {"kind": "new", "calendar_id": "tasks",
                "title": "Viết báo cáo", "outcome": "Bản báo cáo",
                "start": "2099-12-05T11:00:00+07:00",
                "end": "2099-12-05T12:00:00+07:00",
                "todos": ["Dàn ý", "Thu thập nguồn", "Viết", "Review"]}
        assert len(stage_proposals(day, [item])) == 1
        item["end"] = "2099-12-05T10:00:00+07:00"
        with pytest.raises(ValueError):
            stage_proposals(day, [item])


def test_api_context_and_drafts_do_not_require_google_writes():
    from tool_calendar.api import app
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        result = client.get("/api/data/context?day=2099-12-05")
        assert result.status_code == 200, result.text
        assert result.json()["calendar_cache"]["cached_events"] == 1
        ids = stage_proposals(day, [valid_existing(day)])
        listed = client.get("/api/ai/drafts?day=2099-12-05")
        assert listed.status_code == 200
        assert listed.json()["items"][0]["id"] == ids[0]
        change = client.patch("/api/ai/drafts/" + ids[0], json={
            "description": "Kq: 10 slide\nTodo:\n- One\n- Two\n- Three\n- Four"})
        assert change.status_code == 200
        missing = client.post("/api/ai/drafts/not-an-id/apply", json={})
        assert missing.status_code == 400



def test_vanilla_assets_served_without_react_or_vite():
    from tool_calendar.api import app
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert "<html lang=\"vi\">" in home.text
    assert 'src="/app.js"' in home.text
    assert "react-dom" not in home.text.lower()
    assert 'id="start-day"' in home.text
    assert 'id="copy-ai-prompt"' in home.text
    assert 'id="feedback-form"' in home.text
    js = client.get("/app.js")
    css = client.get("/style.css")
    assert js.status_code == css.status_code == 200
    assert "function renderDrafts()" in js.text
    assert "grid-template-columns" in css.text


def test_user_context_does_not_fetch_remote_google_by_itself():
    from tool_calendar.api import app
    client = TestClient(app)
    with (
        isolated_data(),
        patch("tool_calendar.data_pipeline.get_service",
              side_effect=AssertionError("Never fetch Google on context GET")),
    ):
        r = client.get("/api/data/context?day=2099-12-05")
        assert r.status_code == 200
        assert r.json()["tasks"] == []


def test_invalid_draft_edit_does_not_change_memory():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        token = stage_proposals(day, [valid_existing(day)])[0]
        old = list_drafts(day)[0]["description"]
        with pytest.raises(ValueError):
            edit_draft(token, "Kq: Only one\nTodo:\n- Item")
        assert list_drafts(day)[0]["description"] == old


def test_failed_google_apply_releases_proposal_for_review():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        token = stage_proposals(day, [valid_existing(day)])[0]
        with (
            patch("tool_calendar.ai_drafts.get_service", return_value=object()),
            patch("tool_calendar.ai_drafts._apply_existing",
                  side_effect=ValueError("stale source")),
        ):
            with pytest.raises(ValueError, match="stale"):
                apply_draft(token)
        assert len(list_drafts(day)) == 1

def test_bridge_only_ui_has_three_sections_no_manual_calendar_planner():
    from tool_calendar.api import app
    client = TestClient(app)
    page = client.get("/").text
    script = client.get("/app.js").text
    assert all('data-tab="' + x + '"' in page for x in ("chatgpt", "data", "learning"))
    assert 'data-tab="existing"' not in page
    assert 'data-tab="planning"' not in page
    assert 'data-panel="existing"' not in page
    assert 'data-panel="planning"' not in page
    assert 'id="event-list"' not in page
    assert 'id="goal-form"' not in page
    assert 'id="calendar-select"' not in page
    assert "function loadGoals()" not in script
    assert "function generatePlan()" not in script
    assert "function previewEvent()" not in script
    assert "function loadFeedbackEvents()" in script
    assert "Duyệt & ghi Calendar" in script


def test_feedback_event_picker_reads_only_cached_task_ids_without_google():
    from tool_calendar.api import app
    client = TestClient(app)
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        with connect() as db:
            db.execute("INSERT INTO calendar_snapshots VALUES(?,?,?)",
                       ("busy", day.isoformat(), "2099-12-05T00:00:00Z"))
            db.execute("""INSERT INTO calendar_events
              (calendar_id,day,event_id,title,description,start_at,end_at,
               all_day,source_updated_at,cached_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
              ("busy",day.isoformat(),"hidden","(Bận)","",
               "2099-12-05T11:00:00+07:00",
               "2099-12-05T12:00:00+07:00",0,None,"now"))
        with patch("tool_calendar.api.connected_service",
                   side_effect=AssertionError("Should not fetch Google")):
            response = client.get("/api/learning/events?day=2099-12-05")
        assert response.status_code == 200
        items = response.json()["items"]
        assert len(items) == 1
        assert items[0]["event_id"] == "event1"
        assert items[0]["title"] == "Làm slide sản phẩm"


def test_bridged_ai_draft_staging_still_cannot_write_google_unauthorized():
    from tool_calendar.api import app
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        draft_id = stage_proposals(day, [valid_existing(day)])[0]
        with patch("tool_calendar.ai_drafts.get_service",
                   side_effect=AssertionError("Never write during read")):
            assert TestClient(app).get("/api/ai/drafts?day=2099-12-05").status_code == 200
        blocked = TestClient(app).post(
            "/api/ai/drafts/" + draft_id + "/apply", json={})
        assert blocked.status_code == 403
        assert len(list_drafts(day)) == 1


def test_draft_title_can_change_without_changing_source_title():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        token = stage_proposals(day, [valid_existing(day)])[0]
        draft = list_drafts(day)[0]
        assert edit_draft(token, draft["description"], "Tên mới sau khi duyệt")
        with connect() as db:
            row = db.execute("SELECT title,source_title FROM ai_drafts WHERE id=?", (token,)).fetchone()
        assert row["title"] == "Tên mới sau khi duyệt"
        assert row["source_title"] == "Làm slide sản phẩm"
        assert list_drafts(day)[0]["title"] == "Tên mới sau khi duyệt"
        with pytest.raises(ValueError):
            edit_draft(token, draft["description"], " ")
        with pytest.raises(ValueError):
            edit_draft(token, draft["description"], "a\nb")
        assert list_drafts(day)[0]["title"] == "Tên mới sau khi duyệt"


def test_api_edit_title_is_local_only():
    from tool_calendar.api import app
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        token = stage_proposals(day, [valid_existing(day)])[0]
        draft = list_drafts(day)[0]
        with patch("tool_calendar.ai_drafts.get_service", side_effect=AssertionError("No Google write")):
            response = client.patch("/api/ai/drafts/" + token, json={
                "title": "Tên do người dùng sửa", "description": draft["description"]})
        assert response.status_code == 200
        assert list_drafts(day)[0]["title"] == "Tên do người dùng sửa"
        bad = client.patch("/api/ai/drafts/" + token, json={
            "title": " ", "description": draft["description"]})
        assert bad.status_code == 400


def test_old_draft_migrates_source_title_without_losing_edits():
    with isolated_data() as base:
        day = date(2099, 12, 5)
        seed_calendar(day)
        token = stage_proposals(day, [valid_existing(day)])[0]
        from sqlite3 import connect as sqlite_connect
        path = base / "private.sqlite3"
        with sqlite_connect(path) as db:
            db.execute("UPDATE ai_drafts SET source_title=NULL WHERE id=?", (token,))
        with connect() as db:
            row = db.execute("SELECT source_title FROM ai_drafts WHERE id=?", (token,)).fetchone()
            assert row["source_title"] == "Làm slide sản phẩm"


def test_frontend_has_real_confirmation_and_editable_title():
    from tool_calendar.api import app
    js = TestClient(app).get("/app.js").text
    assert "function confirmWrite(message) { return window.confirm(message); }" in js
    assert "titleInput.value = draft.title" in js
    assert "title: newTitle, description: textarea.value" in js


def test_new_draft_window_edit_and_existing_window_refusal():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        new = {"kind": "new", "calendar_id": "tasks", "title": "Kiểm thử",
               "outcome": "Báo cáo", "start": "2099-12-05T09:00:00+07:00",
               "end": "2099-12-05T11:00:00+07:00",
               "todos": ["A", "B", "C", "D"]}
        token_new, token_existing = stage_proposals(day, [new, valid_existing(day)])
        description = next(x for x in list_drafts(day) if x["id"] == token_new)["description"]
        assert edit_draft(token_new, description, start_at="2099-12-05T14:00:00+07:00",
                          end_at="2099-12-05T16:00:00+07:00")
        updated = next(x for x in list_drafts(day) if x["id"] == token_new)
        assert updated["start_at"] == "2099-12-05T14:00:00+07:00"
        with pytest.raises(ValueError, match="20–480"):
            edit_draft(token_new, description, end_at="2099-12-05T23:30:00+07:00")
        existing_description = next(x for x in list_drafts(day)
                                    if x["id"] == token_existing)["description"]
        with pytest.raises(ValueError, match="đã tồn tại"):
            edit_draft(token_existing, existing_description,
                       start_at="2099-12-05T15:00:00+07:00")


def test_preflight_conflict_is_read_only_and_apply_gate_unchanged():
    from tool_calendar.ai_drafts import preflight_draft
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        new = {"kind": "new", "calendar_id": "tasks", "title": "Kiểm thử",
               "outcome": "Báo cáo", "start": "2099-12-05T09:00:00+07:00",
               "end": "2099-12-05T11:00:00+07:00",
               "todos": ["A", "B", "C", "D"]}
        token = stage_proposals(day, [new])[0]
        class ReadOnlyService:
            pass
        with (
            patch("tool_calendar.ai_drafts.get_service", return_value=ReadOnlyService()),
            patch("tool_calendar.ai_drafts.list_calendars", return_value=[
                {"id": "tasks", "selected": True, "accessRole": "owner"}]),
            patch("tool_calendar.ai_drafts.events_from_calendars", return_value=[{
                "start": {"dateTime": "2099-12-05T09:30:00+07:00"},
                "end": {"dateTime": "2099-12-05T10:00:00+07:00"}}]),
            pytest.raises(ValueError, match="Trùng lịch 09:30–10:00"),
        ):
            preflight_draft(token)
        with (
            patch("tool_calendar.ai_drafts.get_service", return_value=ReadOnlyService()),
            patch("tool_calendar.ai_drafts.list_calendars", return_value=[
                {"id": "tasks", "selected": True, "accessRole": "owner"}]),
            patch("tool_calendar.ai_drafts.events_from_calendars", return_value=[]),
        ):
            assert preflight_draft(token)["ready"] is True
        assert list_drafts(day)[0]["status"] == "proposed"


def test_preflight_api_validates_google_without_mutating_it():
    from tool_calendar.api import app
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        token = stage_proposals(day, [valid_existing(day)])[0]
        client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
        with patch("tool_calendar.api.preflight_draft",
                   return_value={"ready": True, "kind": "existing"}) as checker:
            result = client.post('/api/ai/drafts/' + token + '/preflight', json={})
        assert result.status_code == 200 and result.json()['ready']
        checker.assert_called_once_with(token)
        assert list_drafts(day)[0]["status"] == "proposed"
        bad = client.post('/api/ai/drafts/bad/preflight', json={})
        assert bad.status_code == 400


def test_frontend_checks_google_before_confirmation():
    from tool_calendar.api import app
    text = TestClient(app).get('/app.js').text
    preflight = text.index("'/preflight'")
    confirmation = text.index('if (!confirmWrite(')
    application = text.index("'/apply'")
    assert preflight < confirmation < application
    assert "startInput.type = endInput.type = 'datetime-local'" in text


def test_five_daily_task_limit_counts_calendar_and_pending_drafts():
    from tool_calendar.ai_drafts import MAX_DAILY_TASKS
    assert MAX_DAILY_TASKS == 5
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        base = {"kind": "new", "calendar_id": "tasks", "title": "Học kỹ năng",
                "outcome": "Bài luyện tập", "start": "2099-12-05T11:00:00+07:00",
                "end": "2099-12-05T12:00:00+07:00",
                "todos": ["Đọc", "Làm", "Kiểm tra", "Ghi lại"]}
        items = [{**base, "title": f"Việc mới {i}"} for i in range(4)]
        ids = stage_proposals(day, items)
        assert len(ids) == 4
        assert len(list_drafts(day)) == 4
        with pytest.raises(ValueError, match="vượt 5/ngày"):
            stage_proposals(day, [{**base, "title": "Việc thứ sáu"}])
        with pytest.raises(ValueError, match="đã có bản nháp"):
            stage_proposals(day, [valid_existing(day), valid_existing(day)])
        assert len(list_drafts(day)) == 4
        assert build_context(day)["constraints"]["max_priority_tasks"] == 5


def test_existing_draft_does_not_consume_an_extra_daily_slot():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        existing_id = stage_proposals(day, [valid_existing(day)])[0]
        base = {"kind": "new", "calendar_id": "tasks", "outcome": "Bài luyện tập",
                "start": "2099-12-05T11:00:00+07:00",
                "end": "2099-12-05T12:00:00+07:00",
                "todos": ["Đọc", "Làm", "Kiểm tra", "Ghi lại"]}
        assert len(stage_proposals(day,[{**base, "title": f"Việc {i}"}
                                       for i in range(4)])) == 4
        assert len(list_drafts(day)) == 5
        with pytest.raises(ValueError, match="đã có bản nháp"):
            stage_proposals(day, [valid_existing(day)])
        assert existing_id in [d["id"] for d in list_drafts(day)]


def test_hundred_percent_sheet_rating_blocks_future_reproposal():
    from tool_calendar.completion import completed_titles, normalized_title
    with isolated_data():
        before = date(2099, 12, 4)
        tomorrow = date(2099, 12, 5)
        seed_calendar(tomorrow)
        with connect() as db:
            for n, (name, efficiency) in enumerate([
                ("[SMART] Làm slide sản phẩm", 1.0),
                ("Đang học FastAPI", 0.75),
                ("Chưa đánh giá", None),
            ], 1):
                db.execute("INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                           ("fake", 1, n, before.isoformat(), name, 60,
                            efficiency, None, None, "", "now"))
            assert len(completed_titles(db, tomorrow)) == 1
        context = build_context(tomorrow)
        assert context["tasks"] == []
        assert context["completed_tasks_do_not_recommend"] == ["[SMART] Làm slide sản phẩm"]
        assert normalized_title(" [SMART] LÀM  SLIDE SẢN PHẨM ") == normalized_title("Làm slide sản phẩm")
        with pytest.raises(ValueError, match="100%"):
            stage_proposals(tomorrow, [valid_existing(tomorrow)])
        assert list_drafts(tomorrow) == []
        item = {"kind": "new", "calendar_id": "tasks", "title": "Làm slide sản phẩm",
                "outcome": "Bản slide", "start": "2099-12-05T11:00:00+07:00",
                "end": "2099-12-05T12:00:00+07:00",
                "todos": ["Đọc", "Làm", "Kiểm tra", "Ghi lại"]}
        with pytest.raises(ValueError, match="100%"):
            stage_proposals(tomorrow, [item])
        item["title"] = "Đang học FastAPI"
        assert len(stage_proposals(tomorrow, [item])) == 1


def test_hundred_percent_only_blocks_later_days_and_is_reversible():
    with isolated_data():
        day = date(2099, 12, 5)
        seed_calendar(day)
        with connect() as db:
            db.execute("INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       ("fake", 1, 1, day.isoformat(), "Làm slide sản phẩm", 60,
                        1.0, 60, 0, "", "now"))
        assert len(stage_proposals(day, [valid_existing(day)])) == 1
        later = date(2099, 12, 6)
        with connect() as db:
            db.execute("UPDATE sheet_rows SET efficiency=0.8 WHERE row_index=1")
        seed_calendar(later, event_id="event6")
        item = {"kind": "new", "calendar_id": "tasks", "title": "Làm slide sản phẩm",
                "outcome": "Bản slide", "start": "2099-12-06T11:00:00+07:00",
                "end": "2099-12-06T12:00:00+07:00",
                "todos": ["Đọc", "Làm", "Kiểm tra", "Ghi lại"]}
        assert len(stage_proposals(later, [item])) == 1
