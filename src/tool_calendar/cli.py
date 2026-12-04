"""CLI for dry-runs, explicit Calendar writes and optional local scheduling."""
from __future__ import annotations

import argparse
import os
from datetime import date, datetime

from .ai import suggest_four_steps
from .core import TIME_ZONE, plan_day, proposal_for, todo_description
from .google_calendar import create_proposal, events_from_calendars, get_service, list_calendars
from .storage import load_goals


def main() -> None:
    parser = argparse.ArgumentParser(description="Lên kế hoạch SMART cho Google Calendar")
    parser.add_argument("--date", default=date.today().isoformat(), help="YYYY-MM-DD")
    parser.add_argument("--calendar-id", default=os.getenv("GOOGLE_CALENDAR_ID", "primary"))
    parser.add_argument("--busy-calendars", default="", help="IDs phân cách bởi dấu phẩy")
    parser.add_argument("--max-goals", type=int, default=3)
    parser.add_argument("--start-hour", type=int, default=8)
    parser.add_argument("--end-hour", type=int, default=18)
    parser.add_argument("--ai", action="store_true", help="Gọi OpenAI API")
    parser.add_argument("--offline", action="store_true", help="Xem thử mà không đọc Google Calendar")
    parser.add_argument("--apply", action="store_true", help="Ghi các đề xuất vào Google Calendar")
    args = parser.parse_args()

    if args.offline and args.apply:
        parser.error("--offline không thể dùng cùng --apply")
    target = date.fromisoformat(args.date)
    service = None if args.offline else get_service(interactive=False)
    busy = [] if service is None else events_from_calendars(
        service,
        list(dict.fromkeys(
            [args.calendar_id] + [value.strip() for value in args.busy_calendars.split(",") if value.strip()]
        )),
        target,
    )
    goals = load_goals()
    plans, skipped = plan_day(
        goals, target, busy, now=datetime.now(TIME_ZONE), max_goals=args.max_goals,
        start_hour=args.start_hour, end_hour=args.end_hour,
    )
    for line in skipped:
        print("SKIP:", line)
    for plan in plans:
        if args.ai:
            plan = proposal_for(plan.goal, plan.start, suggest_four_steps(plan.goal))
        print(f"\n{plan.start:%H:%M}–{plan.end:%H:%M}: {plan.goal.title}")
        print(todo_description(plan))
        if args.apply:
            result = create_proposal(service, args.calendar_id, plan)
            print("CREATED:", result.get("htmlLink", result.get("id")))


if __name__ == "__main__":
    main()
