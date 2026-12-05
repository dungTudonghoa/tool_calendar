"""No external APIs or private user data are accessed by these tests."""
from __future__ import annotations

import json
import stat
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pytest

from tool_calendar.core import Goal
from tool_calendar.suggestions import category_of, choose_outline, normalize, remember_approved


@pytest.mark.parametrize(("name", "category"), [
    ("Sửa lỗi undefined khi tính phí ship", "debug"),
    ("Đồng bộ Google Calendar sang Sheets", "sync"),
    ("Làm slide seminar về thuật toán", "presentation"),
    ("Ôn tập hình học lớp 9", "study"),
    ("Nghiên cứu bài báo khoa học", "research"),
    ("Phân tích dữ liệu bán hàng", "data"),
    ("Viết code Python cho API", "software"),
    ("Viết báo cáo cuối kỳ", "writing"),
])
def test_rule_classification(name, category):
    assert category_of(name) == category


def test_different_tasks_have_different_actions():
    with TemporaryDirectory() as folder, patch.dict("os.environ", {
        "TOOL_CALENDAR_TODO_EXAMPLES": str(Path(folder) / "examples.json")
    }):
        a, sa = choose_outline(Goal("a", "Làm slide seminar", "Bộ slide", 60))
        b, sb = choose_outline(Goal("b", "Sửa lỗi Python", "Bản sửa", 60))
        c, sc = choose_outline(Goal("c", "Ôn tập Toán", "Bài giải", 60))
        assert len(a) == len(b) == len(c) == 4
        assert a[0][0] != b[0][0] != c[0][0]
        assert sa != sb != sc


def test_remember_only_in_private_file_and_reuse_approved():
    with TemporaryDirectory() as folder, patch.dict("os.environ", {
        "TOOL_CALENDAR_TODO_EXAMPLES": str(Path(folder) / "approved.json")
    }):
        title = "Thiết kế slide giới thiệu thuật toán"
        draft = ("Kq: 10 slide hoàn chỉnh\nTodo:\n"
                 "- Chốt luồng kể chuyện\n- Vẽ sơ đồ tổng quan\n"
                 "- Thiết kế các slide chính\n- Diễn tập thuyết trình")
        assert remember_approved(title, draft)
        saved = Path(folder) / "approved.json"
        assert saved.exists()
        assert stat.S_IMODE(saved.stat().st_mode) == 0o600
        assert json.loads(saved.read_text())["items"][0]["steps"][1] == "Vẽ sơ đồ tổng quan"
        suggestion, source = choose_outline(Goal("x", title, "10 slide hoàn chỉnh", 90))
        assert source == "Đã duyệt trước"
        assert suggestion[1][0] == "Vẽ sơ đồ tổng quan"
        assert remember_approved(title, draft)
        assert len(json.loads(saved.read_text())["items"]) == 1


def test_no_reuse_for_unrelated_tasks_even_same_group():
    with TemporaryDirectory() as folder, patch.dict("os.environ", {
        "TOOL_CALENDAR_TODO_EXAMPLES": str(Path(folder) / "approved.json")
    }):
        assert remember_approved("Slide thiết kế kiến trúc phần mềm",
            "Kq: Bản trình bày\nTodo:\n- A\n- B\n- C\n- D")
        suggestions, source = choose_outline(
            Goal("x", "Slide chứng minh hình học", "Bộ slide", 60))
        assert source != "Đã duyệt trước"
        assert len(suggestions) == 4


def test_invalid_example_not_saved():
    with TemporaryDirectory() as folder, patch.dict("os.environ", {
        "TOOL_CALENDAR_TODO_EXAMPLES": str(Path(folder) / "memory.json")
    }):
        with pytest.raises(ValueError):
            remember_approved("A title", "Kq: invalid\nTodo:\n- 1")
        assert not (Path(folder) / "memory.json").exists()



def test_generated_calendar_title_prefix_does_not_block_memory_match():
    with TemporaryDirectory() as folder, patch.dict("os.environ", {
        "TOOL_CALENDAR_TODO_EXAMPLES": str(Path(folder) / "approved.json")
    }):
        draft = "Kq: Demo API\nTodo:\n- Phân tích\n- Dựng mã\n- Viết test\n- Chạy thử"
        remember_approved("Viết code Python API", draft)
        _, source = choose_outline(Goal("id", "[SMART] Viết code Python API", "Demo API", 60))
        assert source == "Đã duyệt trước"



def test_same_category_different_titles_uses_distinct_topic_text():
    with TemporaryDirectory() as folder, patch.dict("os.environ", {
        "TOOL_CALENDAR_TODO_EXAMPLES": str(Path(folder) / "approved.json")
    }):
        first, source1 = choose_outline(Goal("1", "Làm slide giới thiệu sản phẩm", "Bộ slide", 60))
        second, source2 = choose_outline(Goal("2", "Làm slide hướng dẫn sử dụng", "Bộ slide", 60))
        assert first[0][0] != second[0][0]
        assert "sản phẩm" in first[0][0]
        assert "hướng dẫn" in second[0][0]
        assert source1 == source2 == "Mẫu: Slide / trình bày"


def test_sync_tool_name_with_underscores_is_recognised():
    assert category_of("Cải tiến tool_calendar_sheet v1") == "sync"
