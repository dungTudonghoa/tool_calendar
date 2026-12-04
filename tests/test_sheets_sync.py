"""No Google account or spreadsheet mutations during tests."""
from datetime import date, datetime
from unittest import TestCase
from zoneinfo import ZoneInfo

from tool_calendar.sheets_sync import (
    LogEntry, append_start_row, build_requests, completed_day, dates_to_sync, event_log,
    sheet_serial,
)


class SheetSyncTests(TestCase):
    def test_clip_cross_midnight(self):
        event = {
            "id": "cross-midnight", "summary": "Ôn tập",
            "start": {"dateTime": "2026-12-04T23:30:00+07:00"},
            "end": {"dateTime": "2026-12-05T00:30:00+07:00"},
        }
        day4 = event_log(event, "Tasks", date(2026, 12, 4))
        day5 = event_log(event, "Tasks", date(2026, 12, 5))
        self.assertEqual(day4.minutes, 30)
        self.assertEqual(day5.minutes, 30)
        self.assertNotEqual(day4.key, day5.key)

    def test_skip_all_day(self):
        event = {
            "id": "all-day", "summary": "Holiday",
            "start": {"date": "2026-12-04"}, "end": {"date": "2026-12-05"},
        }
        self.assertIsNone(event_log(event, "Tasks", date(2026, 12, 4)))

    def test_no_overwrite_of_template_rows(self):
        rows = [["Header"], ["1", "Existing"], [], ["Tổng kết"], []]
        self.assertEqual(append_start_row(rows), 5)

    def test_past_dates_with_restart_catch_up(self):
        self.assertEqual(
            dates_to_sync(date(2026, 12, 4), date(2026, 12, 7)),
            [date(2026, 12, 5), date(2026, 12, 6), date(2026, 12, 7)],
        )
        self.assertEqual(dates_to_sync(date(2026, 12, 31), date(2027, 1, 2)), [])

    def test_bootstrap_third_december_and_next_day_cutoff(self):
        self.assertEqual(completed_day(date(2026, 12, 4)), date(2026, 12, 3))
        self.assertEqual(completed_day(date(2026, 12, 5)), date(2026, 12, 4))
        self.assertEqual(dates_to_sync(None, completed_day(date(2026, 12, 4))),
                         [date(2026, 12, 3)])
        self.assertEqual(dates_to_sync(date(2026, 12, 3),
                                       completed_day(date(2026, 12, 5))),
                         [date(2026, 12, 4)])

    def test_only_write_a_to_d_and_f_to_h(self):
        entry = LogEntry("abc", "Review", date(2026, 12, 4), 45, "sync_key=abc")
        actions = build_requests([entry], 21, 998)
        first, second, format_request = actions
        self.assertEqual(first["updateCells"]["start"]["columnIndex"], 0)
        self.assertEqual(second["updateCells"]["start"]["columnIndex"], 5)
        self.assertEqual(len(first["updateCells"]["rows"][0]["values"]), 4)
        self.assertEqual(len(second["updateCells"]["rows"][0]["values"]), 3)
        self.assertEqual(format_request["repeatCell"]["range"]["startColumnIndex"], 2)
        self.assertEqual(format_request["repeatCell"]["cell"]["userEnteredFormat"]["numberFormat"]["pattern"], "dd/MM/yyyy")
        self.assertEqual(first["updateCells"]["rows"][0]["values"][2]["userEnteredValue"]["numberValue"], sheet_serial(date(2026, 12, 4)))
        self.assertIn('IF(E21=""', second["updateCells"]["rows"][0]["values"][0]["userEnteredValue"]["formulaValue"])

    def test_no_rows_no_requests(self):
        self.assertEqual(build_requests([], 21, 998), [])
