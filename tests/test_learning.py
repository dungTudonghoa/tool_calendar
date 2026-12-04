"""Learning loop contracts: human evidence, data privacy and reversible lessons.

No real Google write or personal calendar data is used.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from tool_calendar.core import Goal
from tool_calendar.database import connect
from tool_calendar.learning import (
    capture_approved_draft, context_lessons, delete_feedback, disable_pattern,
    learning_summary, list_feedback, save_feedback, suggest_learned,
)
from tool_calendar.suggestions import choose_outline


DAY = date(2026, 12, 2)
DESCRIPTION = ("Kq: 01 bộ slide hoàn chỉnh\nTodo:\n- Chốt thông điệp chính\n"
               "- Chọn sơ đồ minh họa\n- Dựng slide có dẫn chứng\n- Review và chỉnh sửa")
TITLE = "Làm slide giới thiệu thuật toán"


def fake_event(event_id: str, desc: str = DESCRIPTION, *, day=DAY) -> dict:
    return {
        "id": event_id, "summary": TITLE, "description": desc,
        "start": {"dateTime": day.isoformat() + "T09:00:00+07:00"},
        "end": {"dateTime": day.isoformat() + "T10:00:00+07:00"},
    }


@pytest.fixture
def isolated_db(monkeypatch):
    with tempfile.TemporaryDirectory() as folder:
        monkeypatch.setenv("TOOL_CALENDAR_DB_PATH", str(Path(folder) / "learn.sqlite3"))
        monkeypatch.setenv("TOOL_CALENDAR_DATA", str(Path(folder) / "no-goals.json"))
        monkeypatch.delenv("TOOL_CALENDAR_TODO_EXAMPLES", raising=False)
        yield Path(folder)


def rate(id_: str, outcome="done", quality="good", reason="none", desc=DESCRIPTION):
    return save_feedback("tasks", id_, DAY, fake_event(id_, desc),
                         outcome, quality, reason, actual_minutes=65)


def test_three_explicit_successes_promote_a_pattern(isolated_db):
    assert suggest_learned(TITLE) is None
    first = rate("one")
    assert len(first["feedback_id"]) == 32
    assert learning_summary()["ready_patterns"] == 0
    rate("two")
    assert learning_summary()["ready_patterns"] == 0
    rate("three")
    result = learning_summary()
    assert result["feedback_count"] == 3
    assert result["completed_count"] == 3
    assert result["ready_patterns"] == 1
    assert result["patterns"][0]["confidence"] == "medium"
    learned = suggest_learned(TITLE)
    assert learned is not None
    steps, evidence = learned
    assert steps[0] == "Chốt thông điệp chính"
    assert evidence["positive"] == evidence["observations"] == 3
    proposal, origin = choose_outline(Goal("g1", TITLE, "Bộ slide", 90))
    assert "Bài học" in origin
    assert proposal[2][0] == "Dựng slide có dẫn chứng"
    assert len(context_lessons()["validated_patterns"]) == 1


def test_unrated_approval_is_not_a_success(isolated_db):
    with connect() as db:
        db.execute("""INSERT INTO approved_examples
            (fingerprint,title,outcome,category,steps_json,approved_at)
            VALUES(?,?,?,?,?,?)""",
            ("abc", TITLE, "Kq", "presentation",
             json.dumps(["A", "B", "C", "D"]), "2026-12-02T00:00:00Z"))
    assert learning_summary()["feedback_count"] == 0
    assert suggest_learned(TITLE) is None
    assert context_lessons()["validated_patterns"] == []


def test_partial_or_low_quality_is_not_automatically_promoted(isolated_db):
    rate("one")
    rate("two", "partial", "good", "time")
    rate("three", "done", "poor", "steps")
    result = learning_summary()
    assert result["feedback_count"] == 3
    assert result["ready_patterns"] == 0
    assert result["issue_counts"] == {"time": 1, "steps": 1}
    assert suggest_learned(TITLE) is None


def test_replacing_feedback_does_not_double_count(isolated_db):
    first = rate("one", "done", "good")
    rate("one", "notdone", "poor", "context")
    result = learning_summary()
    assert result["feedback_count"] == 1
    assert result["completed_count"] == 0
    assert result["issue_counts"]["context"] == 1
    assert list_feedback()[0]["id"] == first["feedback_id"]


def test_can_disable_restore_and_delete_learned_pattern(isolated_db):
    for name in ("one", "two", "three"):
        rate(name)
    pat = learning_summary()["patterns"][0]["fingerprint"]
    assert disable_pattern(pat, True) == {"disabled": True}
    assert suggest_learned(TITLE) is None
    assert learning_summary()["ready_patterns"] == 0
    assert disable_pattern(pat, False) == {"disabled": False}
    assert suggest_learned(TITLE) is not None
    feedback = list_feedback()[0]["id"]
    assert delete_feedback(feedback)["deleted"]
    assert learning_summary()["feedback_count"] == 2
    assert learning_summary()["ready_patterns"] == 0
    assert suggest_learned(TITLE) is None
    with connect() as db:
        actions = [r[0] for r in db.execute("SELECT change_type FROM learning_versions")]
    assert "feedback_deleted" in actions
    assert "pattern_disabled" in actions


def test_future_event_and_invalid_rating_are_rejected(isolated_db):
    with pytest.raises(ValueError, match="Chỉ đánh giá sau"):
        save_feedback("tasks", "future", date(2099, 1, 1),
                      fake_event("future", day=date(2099, 1, 1)),
                      "done", "good", "none")
    with pytest.raises(ValueError, match="không hợp lệ"):
        rate("bad", "always", "good")
    assert learning_summary()["feedback_count"] == 0


def test_no_pattern_without_short_todo_section(isolated_db):
    rate("one", desc="Ghi chú cá nhân không có TODO")
    assert learning_summary()["feedback_count"] == 1
    assert learning_summary()["patterns"] == []


def test_approved_draft_captures_initial_and_final_without_promotion(isolated_db):
    record = {
        "id": "a" * 32, "calendar_id": "tasks", "event_id": "one",
        "title": TITLE, "outcome": "01 bộ slide",
        "start_at": "2026-12-02T09:00:00+07:00",
        "end_at": "2026-12-02T10:00:00+07:00",
        "description": DESCRIPTION,
    }
    with connect() as db:
        db.execute("INSERT INTO draft_initials VALUES(?,?,?)",
                   (record["id"], "Kq: original", "2026-12-02T00:00:00Z"))
    capture_approved_draft(record, fake_event("one"))
    with connect() as db:
        approved = db.execute(
            "SELECT initial_description,approved_description FROM task_execution"
        ).fetchone()
    assert approved["initial_description"] == "Kq: original"
    assert approved["approved_description"] == DESCRIPTION
    assert learning_summary()["feedback_count"] == 0
    assert suggest_learned(TITLE) is None


def test_feedback_api_reads_google_without_writing(isolated_db):
    from tool_calendar.api import app
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    fake = MagicMock()
    fake.events.return_value.get.return_value.execute.return_value = fake_event("one")
    payload = {"calendar_id": "tasks", "event_id": "one", "day": DAY.isoformat(),
               "result": "done", "todo_quality": "good", "reason": "none"}
    with patch("tool_calendar.api.connected_service", return_value=fake):
        response = client.post("/api/learning/feedback", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["saved"]
    fake.events.return_value.get.assert_called_once()
    fake.events.return_value.patch.assert_not_called()
    fake.events.return_value.insert.assert_not_called()
    assert client.get("/api/learning/summary").json()["feedback_count"] == 1
    feedback_id = client.get("/api/learning/feedback").json()["items"][0]["id"]
    assert client.delete("/api/learning/feedback/" + feedback_id).status_code == 200
    assert client.get("/api/learning/summary").json()["feedback_count"] == 0


def test_missing_security_header_rejects_feedback(isolated_db):
    from tool_calendar.api import app
    client = TestClient(app)
    response = client.post("/api/learning/feedback", json={
        "calendar_id": "tasks", "event_id": "one", "day": DAY.isoformat(),
        "result": "done", "todo_quality": "good",
    })
    assert response.status_code == 403
    assert learning_summary()["feedback_count"] == 0


def test_compact_context_lessons_do_not_expose_raw_feedback(isolated_db):
    rate("one", "partial", "poor", "time")
    digest = context_lessons()
    encoded = json.dumps(digest, ensure_ascii=False)
    assert digest["feedback_count"] == 1
    assert "private_notes" not in encoded
    assert len(encoded.encode()) < 1600



def test_learning_time_hints_after_three_measured_tasks(isolated_db):
    for name in ("one", "two", "three"):
        rate(name)
    summary = learning_summary()
    assert summary["duration_hints"] == [{
        "category": "presentation", "samples": 3,
        "median_actual_to_planned": 1.08,
    }]
    assert context_lessons()["duration_hints"][0]["category"] == "presentation"


def test_human_rejected_drafts_affect_only_local_priority_signal(isolated_db):
    from tool_calendar.ai_drafts import stage_proposals, dismiss_draft
    with connect() as db:
        db.execute("INSERT INTO calendar_snapshots VALUES(?,?,?)",
                   ("tasks", DAY.isoformat(), "2026-12-02T00:00:00Z"))
        db.execute("""INSERT INTO calendar_events
            (calendar_id,day,event_id,title,description,start_at,end_at,all_day,cached_at)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            ("tasks", DAY.isoformat(), "existing", TITLE, "",
             DAY.isoformat()+"T09:00:00+07:00",
             DAY.isoformat()+"T10:00:00+07:00", 0, "2026-12-02T00:00:00Z"))
    for i in range(3):
        ids = stage_proposals(DAY, [{
            "kind": "existing", "calendar_id": "tasks",
            "event_id": "existing", "title": TITLE, "outcome": "01 bộ slide",
            "todos": ["Chốt dàn ý", "Gom hình", "Dựng slide", "Review"],
        }])
        assert dismiss_draft(ids[0])["dismissed"]
    summary = learning_summary()
    assert summary["decisions_count"] == 3
    assert summary["priority_hints"][0]["approval_rate"] == 0.0
    assert summary["feedback_count"] == 0
    assert summary["ready_patterns"] == 0
    assert summary["recent_decisions"][0]["decision"] == "rejected"
    from tool_calendar.learning import delete_decision
    for decision in summary["recent_decisions"]:
        assert delete_decision(decision["draft_id"])["deleted"]
    assert learning_summary()["priority_hints"] == []


def test_approved_draft_retains_original_and_final_after_mock_google_success(isolated_db):
    from tool_calendar.ai_drafts import apply_draft, edit_draft, stage_proposals
    with connect() as db:
        db.execute("INSERT INTO calendar_snapshots VALUES(?,?,?)",
                   ("tasks", DAY.isoformat(), "2026-12-02T00:00:00Z"))
        db.execute("""INSERT INTO calendar_events
            (calendar_id,day,event_id,title,description,start_at,end_at,all_day,cached_at)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            ("tasks", DAY.isoformat(), "existing", TITLE, "",
             DAY.isoformat()+"T09:00:00+07:00",
             DAY.isoformat()+"T10:00:00+07:00", 0, "2026-12-02T00:00:00Z"))
    ids = stage_proposals(DAY, [{
        "kind": "existing", "calendar_id": "tasks",
        "event_id": "existing", "title": TITLE, "outcome": "01 bộ slide",
        "todos": ["Chốt dàn ý", "Gom hình", "Dựng slide", "Review"],
    }])
    from tool_calendar.ai_drafts import list_drafts
    original = list_drafts(DAY)[0]["description"]
    edited = original.replace("- Review", "- Review & kiểm tra")
    edit_draft(ids[0], edited)
    with (
        patch("tool_calendar.ai_drafts.get_service", return_value=object()),
        patch("tool_calendar.ai_drafts._apply_existing",
              return_value={"id": "existing", "htmlLink": "https://example.invalid"}),
        patch("tool_calendar.ai_drafts.remember_approved", return_value=True),
    ):
        assert apply_draft(ids[0])["applied"]
    with connect() as db:
        row = db.execute("SELECT * FROM task_execution").fetchone()
    assert row["initial_description"] == original
    assert row["approved_description"] == edited
    summary = learning_summary()
    assert summary["decisions_count"] == 1
    assert summary["recent_decisions"][0]["decision"] == "approved"
    assert summary["feedback_count"] == 0


def test_learning_context_stays_bounded_when_evidence_exists(isolated_db):
    from tool_calendar.context_builder import build_context
    for i in range(7):
        rate(f"event-{i}")
    context = build_context(date(2026, 12, 3))
    assert context["learning"]["feedback_count"] == 7
    assert len(context["learning"]["validated_patterns"]) == 1
    assert context["learning"]["validated_patterns"][0]["confidence"] == "high"
    assert len(json.dumps(context, ensure_ascii=False).encode()) < 7000


def test_pattern_fingerprint_validation_and_rejected_draft_route(isolated_db):
    from tool_calendar.api import app
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    assert client.patch("/api/learning/patterns/bad", json={"disabled": True}).status_code == 400
    assert client.delete("/api/learning/decisions/bad").status_code == 400
    assert client.post("/api/ai/drafts/bad/dismiss", json={}).status_code == 400
