"""Run locally with: streamlit run app.py"""
from __future__ import annotations

import os
from datetime import date, datetime
from zoneinfo import ZoneInfo

import streamlit as st

from tool_calendar.ai import suggest_four_steps
from tool_calendar.core import (
    TIME_ZONE, Goal, merge_description, plan_day, proposal_for, todo_description,
)
from tool_calendar.google_calendar import (
    create_proposal, enrich_existing_event, events_from_calendars,
    get_service, list_calendars, list_events,
)
from tool_calendar.storage import load_goals, new_goal, save_goals

st.set_page_config(page_title="Tool Calendar — SMART", page_icon="📅", layout="wide")
st.title("📅 Tool Calendar")
st.caption("Đề xuất việc trong ngày · 4 bước SMART · Google Calendar description")

if "plan_nonce" not in st.session_state:
    st.session_state.plan_nonce = 0

service = None
calendar_list = []
connection_error = ""
try:
    service = get_service(interactive=False)
    calendar_list = list_calendars(service)
except Exception as exc:
    connection_error = str(exc)

with st.sidebar:
    st.subheader("Google Calendar")
    if service is None:
        st.warning("Chưa kết nối với Google Calendar.")
        if st.button("Kết nối Google Calendar", type="primary"):
            try:
                get_service(interactive=True)
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
        st.caption("Cần credentials.json của OAuth Desktop. Xem README.")
    else:
        st.success("Đã kết nối Google Calendar.")
    st.info("Múi giờ: Asia/Ho_Chi_Minh (UTC+7)")
    if os.environ.get("OPENAI_API_KEY"):
        st.caption("AI OpenAI: khả dụng nếu đã cài extra ai.")
    else:
        st.caption("AI OpenAI: chưa cấu hình, vẫn dùng SMART mẫu miễn phí.")

try:
    goals = load_goals()
except Exception as exc:
    st.error(f"Không đọc được danh sách công việc: {exc}")
    st.stop()

writable = [c for c in calendar_list if c.get("accessRole") in ("owner", "writer")]
names = {c["id"]: c.get("summary", c["id"]) for c in calendar_list}
target_default = next((i for i, c in enumerate(writable)
                       if c.get("summary") == "Tasks"), 0)
target_id = None
if writable:
    target_id = st.sidebar.selectbox(
        "Lịch sẽ ghi sự kiện",
        options=[c["id"] for c in writable],
        index=target_default,
        format_func=lambda value: names.get(value, value),
    )
elif service is not None:
    st.sidebar.warning("Không tìm thấy lịch có quyền ghi.")

tabs = st.tabs(["🗓️ Đề xuất ngày", "✅ Tạo 4 TODO cho sự kiện đã có", "⚙️ Dữ liệu"])

with tabs[0]:
    st.subheader("Đầu việc lớn")
    if goals:
        st.dataframe(
            [{
                "Công việc": g.title, "Đầu ra": g.outcome,
                "Thời lượng (phút)": g.estimated_minutes,
                "Ưu tiên (1–5)": g.priority, "Hạn": g.deadline or "—",
                "Đang dùng": "Có" if g.active else "Không",
            } for g in goals],
            hide_index=True, use_container_width=True,
        )
    else:
        st.info("Chưa có công việc lớn. Thêm một công việc trong biểu mẫu bên dưới.")

    with st.expander("➕ Thêm công việc lớn", expanded=not goals):
        with st.form("add_goal"):
            title = st.text_input("Công việc lớn", placeholder="Ví dụ: Soạn bài seminar")
            outcome = st.text_input("Kết quả cần đạt", placeholder="Ví dụ: Bộ slide 15 trang có demo")
            c1, c2, c3 = st.columns(3)
            minutes = c1.number_input("Tổng thời lượng (phút)", 20, 480, 120, step=10)
            priority = c2.slider("Độ ưu tiên", 1, 5, 3)
            deadline = c3.date_input("Hạn hoàn thành", date.today())
            no_deadline = st.checkbox("Không có hạn chót", value=True)
            if st.form_submit_button("Lưu công việc"):
                try:
                    goal = new_goal(title, outcome, int(minutes), int(priority),
                                    "" if no_deadline else deadline.isoformat())
                    save_goals(goals + [goal])
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

    st.subheader("Đề xuất lịch làm việc")
    c1, c2, c3, c4 = st.columns(4)
    target_date = c1.date_input("Ngày cần lên kế hoạch", date.today(), key="target_date")
    max_goals = c2.number_input("Số công việc tối đa", 1, 12, 3)
    start_hour = c3.number_input("Bắt đầu lúc (giờ)", 0, 22, 8)
    end_hour = c4.number_input("Kết thúc lúc (giờ)", int(start_hour) + 1, 24, 18)
    choices = ["SMART mẫu (không dùng AI)"]
    if os.environ.get("OPENAI_API_KEY"):
        choices.append("AI OpenAI")
    mode = st.radio("Cách chia bốn bước", choices, horizontal=True, key="planning_mode")
    busy_ids = []
    if calendar_list:
        default_ids = [c["id"] for c in calendar_list if c.get("selected")
                       and "holiday" not in c["id"].lower()
                       and c.get("summary") != "GCI 2025 9-11"]
        busy_ids = st.multiselect(
            "Các lịch dùng để tránh xung đột",
            options=[c["id"] for c in calendar_list], default=default_ids,
            format_func=lambda value: names.get(value, value),
        )
    else:
        st.warning("Xem thử khi chưa kết nối sẽ không phát hiện lịch bận. Không thể ghi cho đến khi kết nối.")

    if st.button("✨ Tạo đề xuất", type="primary"):
        try:
            busy = (events_from_calendars(
                service, list(dict.fromkeys(busy_ids + ([target_id] if target_id else []))),
                target_date,
            ) if service else [])
            proposals, skipped = plan_day(
                goals, target_date, busy, now=datetime.now(TIME_ZONE),
                start_hour=int(start_hour), end_hour=int(end_hour),
                max_goals=int(max_goals),
            )
            if mode == "AI OpenAI":
                from tool_calendar.core import proposal_for
                proposals = [proposal_for(
                    p.goal, p.start, suggest_four_steps(p.goal),
                ) for p in proposals]
            st.session_state.plan_nonce += 1
            st.session_state.daily_plan = proposals
            st.session_state.skipped = skipped
            st.session_state.plan_calendar_id = target_id
            st.session_state.plan_date = target_date
        except Exception as exc:
            st.error(f"Không thể lập kế hoạch: {exc}")

    if "daily_plan" in st.session_state:
        proposals = st.session_state.daily_plan
        for skipped in st.session_state.get("skipped", []):
            st.warning(skipped)
        if not proposals:
            st.info("Không có đề xuất phù hợp với ngày hoặc khoảng thời gian đã chọn.")
        for p in proposals:
            with st.container(border=True):
                st.markdown(f"**{p.goal.title}**")
                st.caption(f"{p.start.strftime('%H:%M')}–{p.end.strftime('%H:%M')} | {p.goal.estimated_minutes} phút")
                description = st.text_area(
                    "TODO SMART trong description (có thể chỉnh sửa)",
                    value=todo_description(p), height=320,
                    key=f"plan_text_{st.session_state.plan_nonce}_{p.goal.id}",
                )
                if st.button(
                    f"📥 Ghi vào lịch: {p.goal.title}",
                    key=f"save_{st.session_state.plan_nonce}_{p.goal.id}",
                    disabled=service is None or target_id is None,
                ):
                    try:
                        if st.session_state.plan_calendar_id != target_id:
                            raise ValueError("Lịch đích đã đổi. Hãy tạo lại đề xuất trước khi ghi.")
                        if target_date != st.session_state.plan_date:
                            raise ValueError("Ngày đã đổi. Hãy tạo lại đề xuất.")
                        saved = create_proposal(service, target_id, p, description)
                        st.success("Đã tạo sự kiện trên Google Calendar.")
                        if saved.get("htmlLink"):
                            st.link_button("Mở sự kiện Google Calendar", saved["htmlLink"])
                    except Exception as exc:
                        st.error(str(exc))

with tabs[1]:
    st.subheader("Bổ sung TODO SMART vào description của sự kiện hiện có")
    st.caption(
        "Ứng dụng chỉ thay đổi description sau khi bạn bấm xác nhận. "
        "Giữ nguyên tên, thời gian, người tham dự và các ghi chú nằm ngoài phần được quản lý."
    )
    if service is None or target_id is None:
        st.info("Kết nối Google Calendar trước khi sử dụng mục này.")
    else:
        enrich_date = st.date_input("Ngày có công việc", date.today(), key="enrich_day")
        source_cal_id = st.selectbox(
            "Lịch nguồn", options=[c["id"] for c in writable],
            index=next((i for i, c in enumerate(writable)
                        if c.get("summary") == "Tasks"), 0),
            format_func=lambda value: names.get(value, value),
            key="enrich_source",
        )
        try:
            calendar_events = [
                e for e in list_events(service, source_cal_id, enrich_date)
                if e.get("status", "confirmed") != "cancelled"
                and e.get("start", {}).get("dateTime")
                and e.get("end", {}).get("dateTime")
            ]
        except Exception as exc:
            calendar_events = []
            st.error(f"Không đọc được sự kiện: {exc}")

        if not calendar_events:
            st.info("Không có sự kiện có giờ cụ thể trong ngày đã chọn.")
        else:
            by_id = {item["id"]: item for item in calendar_events}
            selected_id = st.selectbox(
                "Chọn sự kiện để phân rã",
                list(by_id),
                format_func=lambda value: (
                    f"{by_id[value].get('summary', 'Không có tên')} — "
                    f"{by_id[value]['start']['dateTime'][11:16]}"
                ),
            )
            event = by_id[selected_id]
            target_outcome = st.text_input(
                "Đầu ra mong muốn của công việc",
                value=f"Hoàn thành 1 kết quả có thể kiểm tra cho {event.get('summary', 'công việc')}",
                key=f"outcome_{source_cal_id}_{selected_id}",
            )
            enrich_mode = st.radio(
                "Cách tạo TODO", choices, horizontal=True, key="enrich_mode"
            )
            if st.button("Xem trước 4 TODO SMART", key="preview_existing"):
                try:
                    start = datetime.fromisoformat(event["start"]["dateTime"].replace("Z", "+00:00"))
                    end = datetime.fromisoformat(event["end"]["dateTime"].replace("Z", "+00:00"))
                    duration = int((end - start).total_seconds() / 60)
                    if not 20 <= duration <= 480:
                        raise ValueError("Sự kiện phải có thời lượng từ 20 đến 480 phút.")
                    goal = Goal(
                        id=f"event_{selected_id}", title=event.get("summary") or "Công việc",
                        outcome=target_outcome, estimated_minutes=duration,
                    )
                    outline = suggest_four_steps(goal) if enrich_mode == "AI OpenAI" else None
                    p = proposal_for(goal, start.astimezone(TIME_ZONE), outline)
                    st.session_state.existing_preview = {
                        "calendar_id": source_cal_id,
                        "event_id": selected_id,
                        "description": event.get("description") or "",
                        "block": todo_description(p),
                    }
                    st.session_state.existing_nonce = st.session_state.get("existing_nonce", 0) + 1
                except Exception as exc:
                    st.error(str(exc))
            preview = st.session_state.get("existing_preview")
            if preview and preview["calendar_id"] == source_cal_id and preview["event_id"] == selected_id:
                block = st.text_area(
                    "Phần TODO SMART sẽ ghi (có thể chỉnh sửa)",
                    value=preview["block"], height=340,
                    key=f"existing_text_{st.session_state.existing_nonce}",
                )
                st.caption("Ghi chú cũ sẽ được giữ lại, trừ phần TODO SMART do ứng dụng tạo trước đó.")
                if st.button("✅ Xác nhận cập nhật description", type="primary"):
                    try:
                        result = enrich_existing_event(
                            service, source_cal_id, selected_id,
                            block=block, expected_description=preview["description"],
                        )
                        st.success("Đã cập nhật description; không thay đổi thời gian sự kiện.")
                        if result.get("htmlLink"):
                            st.link_button("Mở sự kiện", result["htmlLink"])
                        del st.session_state["existing_preview"]
                    except Exception as exc:
                        st.error(str(exc))

with tabs[2]:
    st.subheader("Quản lý công việc đã lưu")
    if goals:
        selected_goal = st.selectbox(
            "Chọn công việc", goals, format_func=lambda g: g.title
        )
        c1, c2 = st.columns(2)
        if c1.button("Bật / tắt công việc", use_container_width=True):
            updated = [Goal(**{**g.to_dict(), "active": not g.active})
                       if g.id == selected_goal.id else g for g in goals]
            save_goals(updated)
            st.rerun()
        if c2.button("Xoá công việc khỏi danh sách", use_container_width=True):
            save_goals([g for g in goals if g.id != selected_goal.id])
            st.rerun()
    st.caption("Dữ liệu lưu tại data/goals.json ở máy chạy ứng dụng, không được commit.")
    st.caption("Các mục [ ] trong Google Calendar description là văn bản, không phải Google Tasks có thể tick tương tác.")
