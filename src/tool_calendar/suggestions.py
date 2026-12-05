"""Free, offline task-specific TODOs and local reuse of approved examples.

Only explicit approvals are saved; previews never train or write data.
"""
from __future__ import annotations

import json
import os
import re
import threading
import unicodedata
from pathlib import Path

from .core import Goal, valid_todo_description
from .private_files import write_private_text

_LOCK = threading.RLock()
STOPWORDS = frozenset({
    "va", "cho", "cua", "ve", "voi", "tren", "trong", "theo", "mot",
    "cac", "nhung", "de", "duoc", "can", "hoan", "thanh", "cong", "viec",
    "ban", "moi", "tiep", "noi", "phan", "ket", "qua", "v1", "v2",
    "01", "02", "03", "04", "co", "la", "mot", "ra", "lai",
})
RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("debug", ("sua loi", "debug", "bug", "khac phuc loi", "fix bug")),
    ("sync", ("dong bo", "sync", "calendar sheets", "calendar sheet", "google sheets", "google sheet")),
    ("presentation", ("slide", "seminar", "thuyet trinh", "powerpoint", "pptx", "presentation")),
    ("study", ("on tap", "bai tap", "de thi", "luyen thi", "hoc tap", "giai de")),
    ("research", ("nghien cuu", "paper", "khao sat", "tai lieu tham khao", "literature review")),
    ("data", ("phan tich du lieu", "excel", "dashboard", "bieu do", "thong ke", "dataset")),
    ("software", ("viet code", "code", "python", "react", "javascript", "api",
                  "phan mem", "ung dung", "repository", "backend", "frontend", "web app", "tool", "du an phan mem")),
    ("writing", ("viet bao cao", "viet bai", "soan thao", "luan van", "bao cao", "tai lieu")),
    ("planning", ("lap ke hoach", "lich trinh", "roadmap", "ke hoach")),
)
# The four steps are generic within a domain, but not the same for all domains.
# A human-approved close match takes precedence over the rules.
TEMPLATES: dict[str, tuple[tuple[str, str], ...]] = {
    "debug": (
        ("Tái hiện lỗi và ghi điều kiện xảy ra", "Một trường hợp lỗi tái hiện được"),
        ("Tìm nguyên nhân trong luồng xử lý", "Nguyên nhân và vị trí sửa"),
        ("Sửa lỗi và thêm kiểm thử hồi quy", "Bản sửa kèm test"),
        ("Chạy lại test, xác nhận không phát sinh lỗi mới", "Kết quả chạy thử"),
    ),
    "sync": (
        ("Xác định dữ liệu nguồn, đích và quy tắc ánh xạ", "Bảng trường dữ liệu"),
        ("Thiết kế cách xử lý trùng, thiếu và lỗi kết nối", "Quy tắc đồng bộ"),
        ("Triển khai luồng đọc, chuyển đổi và ghi dữ liệu", "Luồng đồng bộ hoạt động"),
        ("Kiểm tra dữ liệu cũ, đồng bộ lặp và trường hợp lỗi", "Kết quả thử nghiệm"),
    ),
    "presentation": (
        ("Chốt thông điệp chính và dàn ý trình bày", "Dàn ý các phần"),
        ("Chọn ví dụ, hình ảnh và số liệu minh họa", "Bộ minh họa có nguồn"),
        ("Dựng slide và lời dẫn cho từng phần", "Bản slide có thể trình bày"),
        ("Diễn tập, chỉnh mạch kể chuyện và thời lượng", "Bản slide đã review"),
    ),
    "study": (
        ("Xác định chuyên đề và phần kiến thức cần nắm", "Danh mục kiến thức"),
        ("Tóm tắt công thức, quy tắc và ví dụ mẫu", "Bản ghi chú ôn tập"),
        ("Làm bài tập tiêu biểu theo từng dạng", "Bài đã giải"),
        ("Chữa lỗi và tự kiểm tra lại kiến thức", "Danh sách lỗi và kết quả kiểm tra"),
    ),
    "research": (
        ("Chốt câu hỏi, phạm vi và tiêu chí đánh giá", "Câu hỏi nghiên cứu"),
        ("Tìm nguồn chính và ghi thông tin trích dẫn", "Danh mục nguồn tham khảo"),
        ("Đối chiếu phương pháp và tổng hợp bằng chứng", "Bảng so sánh"),
        ("Kiểm chứng kết luận và viết tóm tắt kết quả", "Bản tổng hợp có dẫn nguồn"),
    ),
    "data": (
        ("Chốt chỉ số cần tính và nguồn dữ liệu", "Danh mục chỉ số"),
        ("Làm sạch và kiểm tra dữ liệu đầu vào", "Bảng dữ liệu đã kiểm tra"),
        ("Tính toán, vẽ biểu đồ và tìm xu hướng", "Kết quả phân tích"),
        ("Đối chiếu số liệu và kết luận ngắn gọn", "Bản tổng hợp kiểm chứng"),
    ),
    "software": (
        ("Chốt chức năng và tiêu chí nghiệm thu", "Danh sách tiêu chí"),
        ("Thiết kế cấu trúc và luồng xử lý chính", "Sơ đồ hoặc khung mã"),
        ("Triển khai chức năng và xử lý trường hợp lỗi", "Phiên bản chạy được"),
        ("Viết test, chạy thử và kiểm tra đầu ra", "Kết quả test"),
    ),
    "writing": (
        ("Chốt người đọc, thông điệp và bố cục", "Dàn ý bản viết"),
        ("Thu thập luận điểm và tài liệu hỗ trợ", "Bộ tư liệu"),
        ("Viết bản nháp theo dàn ý", "Bản nháp hoàn chỉnh"),
        ("Rà soát nội dung, dẫn nguồn và câu chữ", "Bản hoàn thiện"),
    ),
    "planning": (
        ("Chốt mục tiêu, phạm vi và mốc cần đạt", "Danh sách mục tiêu"),
        ("Liệt kê đầu việc, phụ thuộc và nguồn lực", "Danh sách công việc"),
        ("Sắp thứ tự ưu tiên và chia mốc triển khai", "Kế hoạch theo mốc"),
        ("Kiểm tra tính khả thi và cách theo dõi", "Bảng theo dõi"),
    ),
    "general": (
        ("Xác định đầu ra cụ thể và tiêu chí hoàn thành", "Tiêu chí rõ ràng"),
        ("Liệt kê các phần việc và nguồn lực thiết yếu", "Danh sách đầu việc"),
        ("Thực hiện phần chính và tạo đầu ra thử", "Đầu ra có thể kiểm tra"),
        ("Kiểm tra kết quả và hoàn thiện", "Kết quả đã đối chiếu"),
    ),
}


def normalize(value: str) -> str:
    clean_title = re.sub(r"^\\s*\\[SMART\\]\\s*", "", value, flags=re.IGNORECASE)
    raw = unicodedata.normalize("NFKD", clean_title.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in raw if not unicodedata.combining(c))).strip()


def tokens(value: str) -> set[str]:
    return {word for word in normalize(value).split()
            if len(word) >= 2 and word not in STOPWORDS}


def category_of(title: str, outcome: str = "") -> str:
    # The event title is more reliable than the optional short result.
    title_normalized = " " + normalize(title) + " "
    outcome_normalized = " " + normalize(outcome) + " "
    for name, keywords in RULES:
        if any(" " + key + " " in title_normalized for key in keywords):
            return name
    for name, keywords in RULES:
        if any(" " + key + " " in outcome_normalized for key in keywords):
            return name
    return "general"


def example_path() -> Path:
    return Path(os.getenv("TOOL_CALENDAR_TODO_EXAMPLES", "data/todo_examples.json")).expanduser()


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Thư viện TODO cá nhân không đúng định dạng JSON.")
    return data["items"]


def _approved_examples() -> list[dict]:
    # Only explicit JSON overrides (for tests/migration tools) use legacy files.
    if "TOOL_CALENDAR_TODO_EXAMPLES" in os.environ:
        return _read(example_path())
    from .database import connect, import_legacy_once
    with connect() as conn:
        import_legacy_once(conn)
        rows = conn.execute("SELECT title,outcome,category,steps_json FROM "
                            "approved_examples ORDER BY id").fetchall()
        return [{"title": r["title"], "outcome": r["outcome"],
                 "category": r["category"], "steps": json.loads(r["steps_json"])}
                for r in rows]


def approved_count() -> int:
    with _LOCK:
        return len(_approved_examples())


def _similarity(title: str, outcome: str, candidate: dict) -> float:
    a, b = tokens(title), tokens(str(candidate.get("title", "")))
    if not a or not b:
        return 0.0
    if normalize(title) == normalize(str(candidate.get("title", ""))):
        return 1.0
    if len(a & b) < 2:
        return 0.0
    title_overlap = len(a & b) / len(a | b)
    c, d = tokens(outcome), tokens(str(candidate.get("outcome", "")))
    outcome_overlap = len(c & d) / len(c | d) if c and d else 0.0
    return 0.85 * title_overlap + 0.15 * outcome_overlap


LABELS = {
    "debug": "Sửa lỗi", "sync": "Đồng bộ dữ liệu",
    "presentation": "Slide / trình bày", "study": "Học tập",
    "research": "Nghiên cứu", "data": "Phân tích dữ liệu",
    "software": "Lập trình", "writing": "Soạn thảo",
    "planning": "Lập kế hoạch", "general": "Công việc khác",
}
START_ACTIONS = {
    "debug": "Tái hiện lỗi trong: ",
    "sync": "Chốt nguồn và đích dữ liệu cho: ",
    "presentation": "Chốt dàn ý và thông điệp cho: ",
    "study": "Chọn kiến thức cần ôn cho: ",
    "research": "Chốt câu hỏi nghiên cứu về: ",
    "data": "Xác định chỉ số cần phân tích cho: ",
    "software": "Chốt chức năng cần làm cho: ",
    "writing": "Chốt dàn ý và người đọc cho: ",
    "planning": "Chốt mục tiêu và mốc của: ",
}


def task_template(goal: Goal, category: str) -> list[tuple[str, str]]:
    """Put the concrete task in one short action; never invent details."""
    outlines = list(TEMPLATES[category])
    if category in START_ACTIONS:
        topic = re.sub(r"^\\s*\\[SMART\\]\\s*", "", goal.title, flags=re.I).strip()
        topic = " ".join(topic.split())
        if len(topic) > 56:
            topic = topic[:53].rstrip() + "..."
        outlines[0] = (START_ACTIONS[category] + topic, outlines[0][1])
    return outlines


def choose_outline(goal: Goal) -> tuple[list[tuple[str, str]], str]:
    """Prefer proven feedback patterns, then approved similar work, then rules."""
    if "TOOL_CALENDAR_TODO_EXAMPLES" not in os.environ:
        from .learning import suggest_learned
        learned = suggest_learned(goal.title, goal.outcome)
        if learned is not None:
            actions, evidence = learned
            return [(action, "Đã xác minh qua phản hồi") for action in actions], (
                f"Bài học đã kiểm chứng ({evidence['positive']}/{evidence['observations']})")
    category = category_of(goal.title, goal.outcome)
    with _LOCK:
        candidates = _approved_examples()
    best, score = None, 0.0
    for item in reversed(candidates):
        if item.get("category") != category:
            continue
        match = _similarity(goal.title, goal.outcome, item)
        if match > score:
            best, score = item, match
    if score >= (0.75 if category == "general" else 0.66) and best:
        steps = best.get("steps")
        if isinstance(steps, list) and len(steps) == 4 and all(
            isinstance(s, str) and s.strip() for s in steps
        ):
            return [(step, "Hoàn thành và kiểm tra: " + step) for step in steps], "Đã duyệt trước"
    return task_template(goal, category), "Mẫu: " + LABELS[category]


def remember_approved(title: str, description: str) -> bool:
    """Save only after an explicit user choice or a confirmed Google write."""
    if not title.strip() or len(title) > 180 or not valid_todo_description(description):
        raise ValueError("Chỉ ghi nhớ Kq/Todo hợp lệ và có tên công việc.")
    lines = description.strip().splitlines()
    outcome, steps = lines[0][3:].strip(), [line[2:].strip() for line in lines[2:]]
    if not outcome or len(outcome) > 450 or any(len(step) > 250 for step in steps):
        raise ValueError("Kết quả hoặc TODO không hợp lệ.")
    item = {"title": title.strip(), "outcome": outcome,
            "category": category_of(title, outcome), "steps": steps}
    with _LOCK:
        if "TOOL_CALENDAR_TODO_EXAMPLES" in os.environ:
            path = example_path()
            examples = [old for old in _read(path)
                        if (normalize(str(old.get("title", ""))),
                            normalize(str(old.get("outcome", ""))))
                        != (normalize(item["title"]), normalize(outcome))]
            examples.append(item)
            write_private_text(path, json.dumps({"version": 1, "items": examples[-100:]},
                                               ensure_ascii=False, indent=2) + "\n")
        else:
            from hashlib import sha256
            from .database import connect, import_legacy_once, now_iso
            fingerprint = sha256(
                (normalize(item["title"]) + "|" + normalize(outcome)).encode()
            ).hexdigest()
            with connect() as conn:
                import_legacy_once(conn)
                conn.execute("""INSERT INTO approved_examples
                    (fingerprint,title,outcome,category,steps_json,approved_at)
                    VALUES(?,?,?,?,?,?)
                    ON CONFLICT(fingerprint) DO UPDATE SET
                    steps_json=excluded.steps_json, approved_at=excluded.approved_at""",
                    (fingerprint, item["title"], outcome, item["category"],
                     json.dumps(steps, ensure_ascii=False), now_iso()))
                conn.execute("""DELETE FROM approved_examples
                    WHERE id NOT IN (SELECT id FROM approved_examples
                    ORDER BY approved_at DESC, id DESC LIMIT 100)""")
    return True
