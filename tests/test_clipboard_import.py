"""Regression contracts for the no-Remote-Desktop clipboard handoff."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from tool_calendar.ai_drafts import list_drafts
from tool_calendar.api import app
from tool_calendar.database import connect
from test_database_handoff import isolated_data, seed_calendar


def _new(day: date, title: str) -> dict:
    return {
        "kind": "new", "calendar_id": "tasks", "title": title,
        "outcome": "Chương trình chạy được",
        "start": day.isoformat() + "T11:00:00+07:00",
        "end": day.isoformat() + "T12:00:00+07:00",
        "todos": ["Đọc tài liệu", "Luyện tập", "Chạy thử", "Ghi kết quả"],
    }


def test_import_stages_locally_without_google_calls():
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    day = date(2099, 12, 5)
    with isolated_data():
        seed_calendar(day)
        with patch("tool_calendar.ai_drafts.get_service",
                   side_effect=AssertionError("Google write must never occur")):
            response = client.post("/api/ai/drafts/import", json={
                "day": day.isoformat(), "items": [_new(day, "Học C++")]})
        assert response.status_code == 200, response.text
        assert response.json()["google_written"] is False
        assert response.json()["count"] == 1
        assert len(list_drafts(day)) == 1
        assert list_drafts(day)[0]["description"].count("\\n- ") == 4


def test_repeat_import_is_refused_without_duplicate_drafts():
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    day = date(2099, 12, 5)
    data = {"day": day.isoformat(), "items": [_new(day, "Học C++")]}
    with isolated_data():
        seed_calendar(day)
        assert client.post("/api/ai/drafts/import", json=data).status_code == 200
        second = client.post("/api/ai/drafts/import", json=data)
        assert second.status_code == 400
        assert "đã có bản nháp" in second.json()["detail"]
        assert len(list_drafts(day)) == 1


def test_reject_fourth_todo_missing_and_unauthorized_import():
    day = date(2099, 12, 5)
    data = {"day": day.isoformat(), "items": [_new(day, "Học C++")]}
    with isolated_data():
        seed_calendar(day)
        no_header = TestClient(app).post("/api/ai/drafts/import", json=data)
        assert no_header.status_code == 403
        entry = _new(day, "Học C++")
        entry["todos"] = entry["todos"][:3]
        client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
        bad = client.post("/api/ai/drafts/import", json={
            "day": day.isoformat(), "items": [entry]})
        assert bad.status_code == 400
        assert list_drafts(day) == []


def test_import_limit_uses_existing_tasks_and_pending_drafts():
    client = TestClient(app, headers={"X-Tool-Calendar-Request": "1"})
    day = date(2099, 12, 5)
    with isolated_data():
        seed_calendar(day)
        first = client.post("/api/ai/drafts/import", json={
            "day": day.isoformat(), "items": [_new(day, f"Việc {n}") for n in range(4)]})
        assert first.status_code == 200, first.text
        extra = client.post("/api/ai/drafts/import", json={
            "day": day.isoformat(), "items": [_new(day, "Thứ sáu")]})
        assert extra.status_code == 400
        assert "vượt 5/ngày" in extra.json()["detail"]
        assert len(list_drafts(day)) == 4


def test_clipboard_controls_present_and_prompt_not_rdc():
    client = TestClient(app)
    home = client.get("/").text
    js = client.get("/app.js").text
    assert 'id="ai-import-json"' in home
    assert 'id="import-ai-json"' in home
    assert "async function copyAiPrompt()" in js
    assert "Không dùng Remote Desktop Commander" in js
    assert "'/api/ai/drafts/import'" in js
    assert "'/api/ai/drafts/' + enc(draft.id) + '/apply'" in js
