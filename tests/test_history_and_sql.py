"""Offline six-month ingestion and least-privilege SQL reader tests."""
from datetime import date
from unittest.mock import Mock, patch

import pytest

from tool_calendar.history_sync import (
    _event_dates, _event_rows, _sheet_row_in_tab, _expected_months, refresh_six_month_history,
    six_month_cutoff,
)
from tool_calendar.sql_reader import query_readonly, task_history, performance_history
from test_database_handoff import isolated_data, seed_calendar
from tool_calendar.database import connect


def test_six_month_cutoff_leap_and_year_crossing():
    assert six_month_cutoff(date(2026, 12, 6)) == date(2026, 6, 6)
    assert six_month_cutoff(date(2026, 8, 31)) == date(2026, 2, 28)
    assert six_month_cutoff(date(2024, 8, 31)) == date(2024, 2, 29)
    assert six_month_cutoff(date(2027, 1, 2)) == date(2026, 7, 2)


def test_multiday_event_and_private_busy_titles():
    event = {"id": "x", "summary": "Private appointment", "description": "Secret",
             "start": {"dateTime": "2026-12-05T23:30:00+07:00"},
             "end": {"dateTime": "2026-12-07T00:00:00+07:00"}}
    assert list(_event_dates(event, date(2026, 12, 5), date(2026, 12, 7))) == [
        date(2026, 12, 5), date(2026, 12, 6)]
    rows = _event_rows("other", [event], {"tasks"}, date(2026, 12, 5),
                       date(2026, 12, 7), "now")
    assert len(rows) == 2
    assert rows[0][3:5] == ("(Bận)", "")


def test_tab_locale_resolution_with_display_date():
    record = ("2026-03-12", "A task", 30, None, None, None, "", False)
    changed = _sheet_row_in_tab(record, ["", "", "03/12/2026"],
                                {"title": "Tháng 12 (2026)"})
    assert changed[0] == "2026-12-03"
    assert _expected_months(date(2026, 6, 6), date(2026, 12, 6)) == [
        f"Tháng {m} (2026)" for m in range(6, 13)]


def test_sql_read_only_and_private_columns():
    with isolated_data():
        seed_calendar(date(2026, 12, 6))
        result = task_history(date(2026, 12, 1), date(2026, 12, 6))
        assert result["count"] == 1
        assert result["rows"][0]["title"] == "Làm slide sản phẩm"
        assert query_readonly("SELECT COUNT(*) AS n FROM calendar_events")["rows"][0]["n"] == 1
        with connect() as conn:
            conn.execute("INSERT INTO sheet_rows VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                         ("fake", 1, 1, "2026-12-06", "Review", 60, 0.5, 30, 30, "Private", "now"))
        perf = performance_history(date(2026, 12, 1), date(2026, 12, 6))
        assert perf["rows"][0]["weighted_efficiency"] == 0.5
        with pytest.raises(ValueError):
            query_readonly("DELETE FROM calendar_events")
        with pytest.raises(ValueError):
            query_readonly("SELECT * FROM sqlite_master")
        with pytest.raises(ValueError):
            query_readonly("SELECT payload FROM goals")
        with pytest.raises(ValueError):
            query_readonly("SELECT randomblob(100000) FROM calendar_events")
        with pytest.raises(ValueError):
            query_readonly("SELECT title FROM calendar_events; DROP TABLE calendar_events")
        assert query_readonly("SELECT title FROM calendar_events", limit=1)["count"] == 1


def test_history_refresh_failure_preserves_existing_database():
    with isolated_data():
        seed_calendar(date(2026, 12, 6))
        fake = Mock()
        fake.calendarList.return_value.list.return_value.execute.return_value = {
            "items": [{"id": "tasks", "summary": "Tasks", "selected": True}]}
        fake.events.return_value.list.return_value.execute.return_value = {"items": []}
        with patch("tool_calendar.history_sync.get_service", return_value=fake), \
                patch("tool_calendar.history_sync.get_sheets_service", side_effect=RuntimeError("offline")), \
                patch.dict("os.environ", {"TOOL_CALENDAR_SPREADSHEET_ID": "fake"}):
            with pytest.raises(RuntimeError, match="offline"):
                refresh_six_month_history(date(2026, 12, 6))
        with connect() as conn:
            assert conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 1


def test_history_refresh_rotates_atomically_and_preserves_future():
    with isolated_data():
        seed_calendar(date(2026, 5, 30), event_id="expired")
        seed_calendar(date(2026, 12, 6), event_id="stale")
        seed_calendar(date(2026, 12, 7), event_id="future")
        fake = Mock()
        fake.events.return_value.list.return_value.execute.return_value = {"items": [{
            "id": "fresh", "summary": "Recent Task",
            "start": {"dateTime": "2026-12-06T12:00:00+07:00"},
            "end": {"dateTime": "2026-12-06T13:00:00+07:00"}}]}
        sheets = Mock()
        sheets.spreadsheets.return_value.get.return_value.execute.return_value = {
            "sheets": [{"properties": {"sheetId": 2, "title": "Tháng 12 (2026)"}}]}
        sheets.spreadsheets.return_value.values.return_value.get.return_value.execute.return_value = {"values": []}
        with patch("tool_calendar.history_sync.get_service", return_value=fake), \
                patch("tool_calendar.history_sync.list_calendars", return_value=[
                    {"id": "tasks", "summary": "Tasks", "selected": True}]), \
                patch("tool_calendar.history_sync.get_sheets_service", return_value=sheets), \
                patch.dict("os.environ", {"TOOL_CALENDAR_SPREADSHEET_ID": "fake"}):
            result = refresh_six_month_history(date(2026, 12, 6))
        assert result["calendar_rows"] == 1
        assert result["sheet_coverage_partial"]
        assert "Tháng 6 (2026)" in result["missing_sheet_tabs"]
        with connect() as conn:
            rows = conn.execute("SELECT day,event_id FROM calendar_events ORDER BY day").fetchall()
            assert [tuple(row) for row in rows] == [
                ("2026-12-06", "fresh"), ("2026-12-07", "future")]
            assert conn.execute("SELECT COUNT(*) FROM calendar_snapshots WHERE day='2026-12-06'").fetchone()[0] == 1
