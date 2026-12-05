"""No Google account or spreadsheet mutations during tests."""
from datetime import date, datetime
from unittest import TestCase
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

from tool_calendar.sheet_layout import legacy_repair_requests
from tool_calendar.sheets_sync import (
    LogEntry, append_start_row, build_requests, completed_day, dates_to_sync, event_log,
    sheet_serial, sync_day, reorder_requests, collect_entries,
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

    def test_complete_daily_block_does_not_touch_efficiency(self):
        entry = LogEntry("abc", "Review", date(2026, 12, 4), 45, "sync_key=abc")
        actions = build_requests([entry], 21, 998)
        writes = [req["updateCells"] for req in actions if "updateCells" in req]
        left, right = writes[-2:]
        self.assertEqual((left["start"]["rowIndex"], left["start"]["columnIndex"]),
                         (21, 0))  # Row 22, columns A:D
        self.assertEqual((right["start"]["rowIndex"], right["start"]["columnIndex"]),
                         (21, 5))  # Row 22, columns F:H
        self.assertEqual(len(left["rows"][0]["values"]), 4)
        self.assertEqual(len(right["rows"][0]["values"]), 3)
        self.assertEqual(left["rows"][0]["values"][2]["userEnteredValue"]["numberValue"],
                         sheet_serial(date(2026, 12, 4)))
        self.assertIn('IF(E22=""', right["rows"][0]["values"][0]["userEnteredValue"]["formulaValue"])
        pastes = [req["copyPaste"] for req in actions if "copyPaste" in req]
        self.assertEqual([x["pasteType"] for x in pastes],
                         ["PASTE_NORMAL", "PASTE_FORMAT"])
        self.assertEqual(pastes[0]["source"]["startRowIndex"], 12)
        self.assertEqual(pastes[1]["source"]["startRowIndex"], 13)
        self.assertEqual(pastes[1]["destination"]["startRowIndex"], 21)
        self.assertEqual(pastes[1]["destination"]["endRowIndex"], 22)
        self.assertTrue(any(r.get("repeatCell", {}).get("cell", {})
                            .get("userEnteredFormat", {}).get("wrapStrategy") == "CLIP"
                            for r in actions))

    def test_summary_is_yellow_and_formula_respects_unknown_efficiency(self):
        actions = build_requests([LogEntry("abc", "Review", date(2026, 12, 4),
                                           45, "sync_key=abc")], 21, 998)
        merges = [r["mergeCells"]["range"] for r in actions if "mergeCells" in r]
        self.assertEqual(len(merges), 2)
        self.assertEqual(merges[0]["startRowIndex"], 22)  # Row 23 total
        self.assertEqual((merges[0]["startColumnIndex"], merges[0]["endColumnIndex"]),
                         (0, 5))
        yellow = next(r["repeatCell"]["cell"]["userEnteredFormat"]
                      for r in actions if "repeatCell" in r and
                      r["repeatCell"]["range"]["startRowIndex"] == 22 and
                      r["repeatCell"]["range"]["startColumnIndex"] == 0)
        self.assertEqual(yellow["backgroundColor"],
                         {"red": 1, "green": 1, "blue": 0})
        formulas = [r["updateCells"] for r in actions if "updateCells" in r and
                    r["updateCells"]["start"]["rowIndex"] == 22 and
                    r["updateCells"]["start"]["columnIndex"] == 5]
        self.assertEqual(len(formulas), 1)
        self.assertIn('COUNT(E22:E22)=0',
                      formulas[0]["rows"][0]["values"][0]["userEnteredValue"]["formulaValue"])

    def test_expands_grid_for_header_data_and_total(self):
        actions = build_requests([LogEntry("abc", "Review", date(2026, 12, 4),
                                           45, "sync_key=abc")], 998, 998)
        self.assertEqual(actions[0]["appendDimension"]["length"], 2)

    def test_legacy_repair_shifts_only_left_side_and_preserves_notes(self):
        requests = legacy_repair_requests(1646448437, 21, 6)
        move = requests[0]["insertRange"]
        self.assertEqual((move["range"]["startRowIndex"],
                          move["range"]["endRowIndex"]), (20, 22))
        self.assertEqual((move["range"]["startColumnIndex"],
                          move["range"]["endColumnIndex"]), (0, 8))
        self.assertEqual(move["shiftDimension"], "ROWS")
        rewrite = requests[-1]["updateCells"]
        self.assertEqual((rewrite["start"]["rowIndex"],
                          rewrite["start"]["columnIndex"]), (22, 5))
        self.assertEqual(len(rewrite["rows"]), 6)
        self.assertIn('D23*E23', rewrite["rows"][0]["values"][0]
                      ["userEnteredValue"]["formulaValue"])

    def test_manual_sync_appends_only_unseen_keys(self):
        sheet = MagicMock()
        entries = [
            LogEntry("known", "Existing", date(2026, 12, 4), 45, "sync_key=known"),
            LogEntry("new", "New", date(2026, 12, 4), 60, "sync_key=new"),
        ]
        with (patch("tool_calendar.sheets_sync.collect_entries", return_value=entries),
              patch("tool_calendar.sheets_sync.inspect_target", return_value=(123, 100)),
              patch("tool_calendar.sheets_sync.existing_rows",
                    return_value=([["existing"]], {"known"}))):
            result = sync_day(object(), sheet, ["Tasks"], date(2026, 12, 4), True)
        self.assertEqual(result["source_events"], 2)
        self.assertEqual(result["new_rows"], 1)
        call = sheet.spreadsheets.return_value.batchUpdate.call_args
        self.assertIsNotNone(call)
        changes = call.kwargs["body"]["requests"]
        writes = [r["updateCells"] for r in changes if "updateCells" in r]
        self.assertEqual(writes[-2]["rows"][0]["values"][1]
                         ["userEnteredValue"]["stringValue"], "New")
        self.assertTrue(all(w["start"]["columnIndex"] != 4 for w in writes))

    def test_manual_sync_replay_does_not_duplicate(self):
        sheet = MagicMock()
        entry = LogEntry("already", "Existing", date(2026, 12, 4),
                         45, "sync_key=already")
        with (patch("tool_calendar.sheets_sync.collect_entries", return_value=[entry]),
              patch("tool_calendar.sheets_sync.inspect_target", return_value=(123, 100)),
              patch("tool_calendar.sheets_sync.existing_rows",
                    return_value=([["existing"]], {"already"}))):
            result = sync_day(object(), sheet, ["Tasks"], date(2026, 12, 4), True)
        self.assertEqual(result["new_rows"], 0)
        sheet.spreadsheets.return_value.batchUpdate.assert_not_called()

    def test_calendar_entries_sorted_by_local_start_not_title(self):
        events = [
            {"id": "late", "summary": "A task", "start": {"dateTime": "2026-12-05T17:00:00+07:00"},
             "end": {"dateTime": "2026-12-05T18:00:00+07:00"}},
            {"id": "early", "summary": "Z task", "start": {"dateTime": "2026-12-05T08:00:00+07:00"},
             "end": {"dateTime": "2026-12-05T09:00:00+07:00"}},
        ]
        with patch("tool_calendar.sheets_sync.list_events", return_value=events):
            entries = collect_entries(object(), ["Tasks"], date(2026, 12, 5))
        self.assertEqual([entry.title for entry in entries], ["Z task", "A task"])

    def test_reorder_only_task_block_preserves_efficiency_and_side_calendar(self):
        day = date(2026, 12, 5)
        early = LogEntry("early", "Late alphabet", day, 30, "sync_key=early",
                         datetime(2026, 12, 5, 8, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")))
        late = LogEntry("late", "Early alphabet", day, 60, "sync_key=late",
                        datetime(2026, 12, 5, 17, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")))
        rows = [[], ["Header"], ["1", late.title, "", "", "75%", "", "", late.notes],
                ["2", early.title, "", "", "30%", "", "", early.notes], ["Tổng kết"]]
        actions = reorder_requests(rows, [early, late])
        self.assertEqual(len(actions), 3)
        sorted_region = actions[1]["sortRange"]["range"]
        self.assertEqual((sorted_region["startRowIndex"], sorted_region["endRowIndex"]),
                         (2, 4))
        self.assertEqual((sorted_region["startColumnIndex"], sorted_region["endColumnIndex"]),
                         (0, 8))
        self.assertEqual(actions[0]["updateCells"]["start"]["columnIndex"], 0)
        self.assertEqual(actions[2]["updateCells"]["start"]["columnIndex"], 5)
        self.assertEqual(actions[0]["updateCells"]["rows"][0]["values"][0]
                         ["userEnteredValue"]["numberValue"], 2)
        self.assertFalse(any("moveDimension" in action for action in actions))
        self.assertEqual(reorder_requests(rows[:2] + [rows[3], rows[2], rows[4]],
                                          [early, late]), [])

    def test_replay_reorders_existing_rows_without_appending(self):
        sheet = MagicMock()
        day = date(2026, 12, 5)
        early = LogEntry("early", "Z", day, 30, "sync_key=early",
                         datetime(2026, 12, 5, 8, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")))
        late = LogEntry("late", "A", day, 60, "sync_key=late",
                        datetime(2026, 12, 5, 17, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")))
        with (patch("tool_calendar.sheets_sync.collect_entries", return_value=[early, late]),
              patch("tool_calendar.sheets_sync.inspect_target", return_value=(123, 100)),
              patch("tool_calendar.sheets_sync.existing_rows", return_value=(
                  [["Header"], ["1", "A", "", "", "90%", "", "", "sync_key=late"],
                   ["2", "Z", "", "", "50%", "", "", "sync_key=early"], ["Tổng kết"]],
                  {"early", "late"}))):
            result = sync_day(object(), sheet, ["Tasks"], day, True)
        self.assertEqual(result["new_rows"], 0)
        actions = sheet.spreadsheets.return_value.batchUpdate.call_args.kwargs["body"]["requests"]
        self.assertTrue(any("sortRange" in action for action in actions))
        self.assertFalse(any("appendDimension" in action for action in actions))

    def test_no_rows_no_requests(self):
        self.assertEqual(build_requests([], 21, 998), [])
