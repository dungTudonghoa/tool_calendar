"""Regression tests for local bridge configuration loading."""
from __future__ import annotations

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from tool_calendar.local_env import load_local_env
from tool_calendar.data_pipeline import refresh_sheet


def test_reads_env_without_executing_commands(tmp_path: Path):
    target = tmp_path / "executed"
    env_file = tmp_path / ".env"
    env_file.write_text("# private settings\nTOOL_CALENDAR_SPREADSHEET_ID=example_id\n" +
                        "NON_SHELL_VALUE=$(touch " + str(target) + ")\n", encoding="utf-8")
    with patch.dict(os.environ, {}, clear=True):
        load_local_env(env_file)
        assert os.environ["TOOL_CALENDAR_SPREADSHEET_ID"] == "example_id"
        assert os.environ["NON_SHELL_VALUE"].startswith("$(touch ")
    assert not target.exists()


def test_explicit_environment_precedence(tmp_path: Path):
    env_file = tmp_path / ".env"
    env_file.write_text("TOOL_CALENDAR_SPREADSHEET_ID=file_value\n", encoding="utf-8")
    with patch.dict(os.environ, {"TOOL_CALENDAR_SPREADSHEET_ID": "exported_value"}):
        load_local_env(env_file)
        assert os.environ["TOOL_CALENDAR_SPREADSHEET_ID"] == "exported_value"


def test_missing_sheet_id_reports_specific_setting():
    with patch.dict(os.environ, {"TOOL_CALENDAR_SPREADSHEET_ID": ""}):
        with pytest.raises(ValueError, match="TOOL_CALENDAR_SPREADSHEET_ID"):
            refresh_sheet()
