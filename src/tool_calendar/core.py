"""Pure planning logic. No network access or credential requirements."""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

TIME_ZONE = ZoneInfo("Asia/Ho_Chi_Minh")
BEGIN = "[TOOL_CALENDAR:SMART:BEGIN]"
END = "[TOOL_CALENDAR:SMART:END]"
MANAGED_BLOCK = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
# New descriptions have no visible markers; only replace an exact trailing
# Kq/Todo section to avoid erasing unrelated notes.
PLAIN_BLOCK = re.compile(r"(?m)^Kq:[^\n]*\nTodo:\n(?:- [^\n]+\n){3}- [^\n]+(?=\n\n|\Z)")


@dataclass(frozen=True)
class Goal:
    id: str
    title: str
    outcome: str
    estimated_minutes: int = 120
    priority: int = 3
    deadline: str = ""
    active: bool = True

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.title.strip() or not self.outcome.strip():
            raise ValueError("Mã, tên công việc và đầu ra không được để trống.")
        if not 20 <= self.estimated_minutes <= 480:
            raise ValueError("Thời lượng phải trong khoảng 20–480 phút.")
        if not 1 <= self.priority <= 5:
            raise ValueError("Độ ưu tiên phải từ 1 đến 5.")
        if self.deadline:
            date.fromisoformat(self.deadline)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Goal:
        return cls(
            id=str(value["id"]), title=str(value["title"]),
            outcome=str(value["outcome"]),
            estimated_minutes=int(value.get("estimated_minutes", 120)),
            priority=int(value.get("priority", 3)),
            deadline=str(value.get("deadline", "")),
            active=bool(value.get("active", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Step:
    title: str
    deliverable: str
    minutes: int
    due: datetime


@dataclass(frozen=True)
class Proposal:
    goal: Goal
    start: datetime
    end: datetime
    steps: tuple[Step, ...]


def _split_minutes(total: int) -> list[int]:
    if total < 20:
        raise ValueError("Cần tối thiểu 20 phút để chia thành bốn bước.")
    # Four realistic stages, with at least 5 minutes per stage.
    remaining = total - 20
    weights = [0.15, 0.20, 0.45, 0.20]
    extra = [int(remaining * value) for value in weights]
    extra[2] += remaining - sum(extra)
    return [5 + n for n in extra]


def smart_steps(
    goal: Goal,
    start: datetime,
    ai_outline: list[tuple[str, str]] | None = None,
) -> tuple[Step, ...]:
    """Construct exactly four measurable, time-bound tasks."""
    if start.tzinfo is None:
        raise ValueError("Thời gian bắt đầu phải có múi giờ.")
    if ai_outline is not None:
        if len(ai_outline) != 4 or any(not a.strip() or not b.strip() for a, b in ai_outline):
            raise ValueError("AI phải trả về đúng 4 bước có tên và kết quả.")
        outlines = [(a.strip(), b.strip()) for a, b in ai_outline]
    else:
        # These are deliberately short editable prompts, not invented
        # domain-specific tasks. Time budgets stay in the internal plan only.
        outlines = [
            ("Chốt nội dung và đầu ra cần làm", "Nội dung đã thống nhất"),
            ("Chuẩn bị dữ liệu, tài liệu và công cụ", "Đầu vào sẵn sàng"),
            (f"Thực hiện: {goal.title}", goal.outcome),
            ("Kiểm tra và hoàn thiện kết quả", "Đầu ra đã rà soát"),
        ]
    cursor = start
    steps: list[Step] = []
    for (title, deliverable), minutes in zip(outlines, _split_minutes(goal.estimated_minutes)):
        cursor += timedelta(minutes=minutes)
        steps.append(Step(title=title, deliverable=deliverable, minutes=minutes, due=cursor))
    return tuple(steps)


def proposal_for(goal: Goal, start: datetime, ai_outline: list[tuple[str, str]] | None = None) -> Proposal:
    steps = smart_steps(goal, start, ai_outline)
    return Proposal(goal=goal, start=start, end=steps[-1].due, steps=steps)


def _one_line(text: str) -> str:
    """Keep descriptions scannable even when users enter multiline titles."""
    return " ".join(text.split())


def todo_description(proposal: Proposal) -> str:
    """Only a result and four short bullet lines go into Calendar."""
    return "\n".join([
        f"Kq: {_one_line(proposal.goal.outcome)}",
        "Todo:",
        *(f"- {_one_line(step.title)}" for step in proposal.steps),
    ])


def valid_todo_description(text: str) -> bool:
    """A manually edited draft must still contain four non-empty bullets."""
    lines = text.strip().splitlines()
    return (
        len(lines) == 6 and lines[0].startswith("Kq:") and lines[0][3:].strip()
        and lines[1] == "Todo:"
        and all(line.startswith("- ") and line[2:].strip() for line in lines[2:])
    )


def merge_description(previous: str | None, new_block: str) -> str:
    """Replace legacy or trailing short TODOs; keep unrelated notes intact."""
    text = (previous or "").rstrip()
    if MANAGED_BLOCK.search(text):
        return MANAGED_BLOCK.sub(lambda _: new_block, text, count=1).strip()
    if PLAIN_BLOCK.search(text):
        return PLAIN_BLOCK.sub(lambda _: new_block, text, count=1)
    return (text + "\n\n" + new_block).strip() if text else new_block


def event_marker(event: dict[str, Any]) -> str | None:
    private = (event.get("extendedProperties") or {}).get("private") or {}
    if private.get("tool_calendar_goal_id"):
        return str(private["tool_calendar_goal_id"])
    found = re.search(r"(?m)^tool_calendar_goal_id=([^\s]+)$", event.get("description") or "")
    return found.group(1) if found else None


def _event_dt(boundary: dict[str, str], tz: ZoneInfo) -> datetime:
    if boundary.get("dateTime"):
        value = datetime.fromisoformat(boundary["dateTime"].replace("Z", "+00:00"))
        return value.replace(tzinfo=tz) if value.tzinfo is None else value.astimezone(tz)
    return datetime.combine(date.fromisoformat(boundary["date"]), time.min, tzinfo=tz)


def busy_periods(events: list[dict[str, Any]], tz: ZoneInfo = TIME_ZONE) -> list[tuple[datetime, datetime]]:
    periods: list[tuple[datetime, datetime]] = []
    for item in events:
        if item.get("status") == "cancelled" or item.get("transparency") == "transparent":
            continue
        if not item.get("start") or not item.get("end"):
            continue
        start = _event_dt(item["start"], tz)
        end = _event_dt(item["end"], tz)
        if start < end:
            periods.append((start, end))
    return merge_intervals(periods)


def merge_intervals(intervals: list[tuple[datetime, datetime]]) -> list[tuple[datetime, datetime]]:
    combined: list[tuple[datetime, datetime]] = []
    for left, right in sorted(intervals):
        if combined and left <= combined[-1][1]:
            previous, previous_end = combined[-1]
            combined[-1] = (previous, max(previous_end, right))
        else:
            combined.append((left, right))
    return combined


def _round_up_15(value: datetime) -> datetime:
    rounded = value.replace(second=0, microsecond=0)
    if rounded < value:
        rounded += timedelta(minutes=1)
    minute_add = (-rounded.minute) % 15
    return rounded + timedelta(minutes=minute_add)



def _planning_window(day: date, now: datetime | None,
                     start_hour: int, end_hour: int) -> tuple[datetime, datetime]:
    window_start = datetime.combine(day, time(start_hour), TIME_ZONE)
    if end_hour == 24:
        window_end = datetime.combine(day + timedelta(days=1), time.min, TIME_ZONE)
    else:
        window_end = datetime.combine(day, time(end_hour), TIME_ZONE)
    if now is not None:
        aware_now = now if now.tzinfo else now.replace(tzinfo=TIME_ZONE)
        window_start = max(window_start, _round_up_15(aware_now.astimezone(TIME_ZONE)))
    return window_start, window_end


def _available_start(intervals: list[tuple[datetime, datetime]],
                     window_start: datetime, window_end: datetime,
                     duration: timedelta) -> datetime | None:
    cursor = window_start
    for busy_start, busy_end in intervals:
        if busy_end <= cursor:
            continue
        if cursor + duration <= min(busy_start, window_end):
            break
        cursor = max(cursor, _round_up_15(busy_end))
    return cursor if cursor + duration <= window_end else None


def plan_day(
    goals: list[Goal],
    day: date,
    events: list[dict[str, Any]],
    *,
    now: datetime | None = None,
    start_hour: int = 8,
    end_hour: int = 18,
    max_goals: int = 3,
    break_minutes: int = 10,
) -> tuple[list[Proposal], list[str]]:
    """Place priority-ranked goals into free continuous slots, without conflicts."""
    if not (0 <= start_hour < end_hour <= 24):
        raise ValueError("Giờ làm việc không hợp lệ.")
    if not 1 <= max_goals <= 20 or not 0 <= break_minutes <= 120:
        raise ValueError("Giới hạn hoặc thời gian nghỉ không hợp lệ.")
    window_start, window_end = _planning_window(day, now, start_hour, end_hour)
    if window_start >= window_end:
        return [], ["Không còn thời gian làm việc trong ngày đã chọn."]

    existing = {marker for event in events if (marker := event_marker(event))}
    intervals = busy_periods(events)
    ranked = sorted(
        (g for g in goals if g.active),
        key=lambda g: (-g.priority, g.deadline or "9999-12-31", g.title.casefold()),
    )
    proposals: list[Proposal] = []
    skipped: list[str] = []
    for goal in ranked:
        if len(proposals) >= max_goals:
            break
        if goal.id in existing:
            skipped.append(f"{goal.title}: đã có trên lịch (không tạo trùng).")
            continue
        start = _available_start(intervals, window_start, window_end,
                                 timedelta(minutes=goal.estimated_minutes))
        if start is None:
            skipped.append(f"{goal.title}: không tìm được khoảng trống {goal.estimated_minutes} phút.")
            continue
        proposal = proposal_for(goal, start)
        proposals.append(proposal)
        intervals = merge_intervals(
            intervals + [(proposal.start, proposal.end + timedelta(minutes=break_minutes))])
    return proposals, skipped
