"""Monthly goal source remains private and month-scoped."""
from __future__ import annotations

import os
import tempfile
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from tool_calendar.api import app
from tool_calendar.context_builder import build_context
from tool_calendar.monthly_goals import list_monthly_goals, save_monthly_goals


@pytest.fixture
def private_db():
    with tempfile.TemporaryDirectory() as folder:
        with patch.dict(os.environ, {"TOOL_CALENDAR_DB_PATH": str(Path(folder) / "db.sqlite3")}):
            yield


def test_monthly_goal_save_scope_replace_and_empty(private_db):
    save_monthly_goals("2026-12", ["30 bài Reading IELTS", "Học C++"])
    save_monthly_goals("2027-01", ["Học FastAPI"])
    assert list_monthly_goals("2026-12") == ["30 bài Reading IELTS", "Học C++"]
    assert build_context(date(2026, 12, 10))["monthly_goals"]["total"] == 2
    assert build_context(date(2027, 1, 10))["monthly_goals"]["items"] == ["Học FastAPI"]
    assert build_context(date(2027, 2, 10))["monthly_goals"]["items"] == []
    save_monthly_goals("2026-12", [])
    assert list_monthly_goals("2026-12") == []


def test_validation_preserves_previous_data(private_db):
    save_monthly_goals("2026-12", ["Học C++"])
    for goals in (["Học C++", " học c++ "], ["a\nb"], ["x" * 181], [""]):
        with pytest.raises(ValueError):
            save_monthly_goals("2026-12", goals)
    with pytest.raises(ValueError):
        list_monthly_goals("2026-13")
    with pytest.raises(ValueError):
        save_monthly_goals("2026-12", [str(i) for i in range(31)])
    assert list_monthly_goals("2026-12") == ["Học C++"]


def test_context_is_bounded_when_month_has_many_goals(private_db):
    save_monthly_goals("2026-12", [f"Mục tiêu tháng {i} " + "x" * 145 for i in range(30)])
    result = build_context(date(2026, 12, 10), max_bytes=2500)
    assert result["monthly_goals"]["total"] == 30
    assert result["monthly_goals"]["included"] < 30
    assert len(__import__("json").dumps(result, ensure_ascii=False).encode()) <= 2500


def test_api_requires_header_and_never_calls_google(private_db):
    client = TestClient(app)
    response = client.put("/api/monthly-goals?month=2026-12", json={"items":["Học C++"]})
    assert response.status_code == 403
    response = client.put("/api/monthly-goals?month=2026-12",
                          json={"items":["Học C++"]},
                          headers={"X-Tool-Calendar-Request":"1"})
    assert response.status_code == 200
    assert client.get("/api/monthly-goals?month=2026-12").json()["items"] == ["Học C++"]
    assert client.get("/api/data/context?day=2026-12-10").json()["monthly_goals"]["items"] == ["Học C++"]
    assert client.get("/api/monthly-goals?month=2026-00").status_code == 400
