"""Optional OpenAI generation; never called unless the user chooses AI."""
from __future__ import annotations

import os

from .core import Goal


def suggest_four_steps(goal: Goal) -> list[tuple[str, str]]:
    """The user chooses this explicitly; goal text is sent to the API."""
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("Thiếu OPENAI_API_KEY. Hãy dùng chế độ SMART mẫu.")
    try:
        from openai import OpenAI
        from pydantic import BaseModel, Field
    except ImportError as exc:
        raise RuntimeError("Cài tùy chọn AI: pip install -e '.[ai]'") from exc

    class Item(BaseModel):
        title: str
        deliverable: str

    class FourSteps(BaseModel):
        steps: list[Item] = Field(min_length=4, max_length=4)

    client = OpenAI()
    response = client.responses.parse(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        input=[
            {
                "role": "system",
                "content": (
                    "Bạn lập kế hoạch công việc bằng tiếng Việt. Tạo ĐÚNG 4 bước "
                    "SMART cụ thể, theo thứ tự thực hiện, không lặp lại. "
                    "Mỗi bước phải đo được bằng một sản phẩm đầu ra rõ ràng "
                    "(số lượng, tiêu chí, file, checklist...). "
                    "Tổng thời gian phải khả thi; hạn chót sẽ do ứng dụng thêm. "
                    "Không nêu thông tin chưa biết như sự kiện đã hoàn thành."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Công việc lớn: {goal.title}\n"
                    f"Đầu ra: {goal.outcome}\n"
                    f"Thời lượng: {goal.estimated_minutes} phút"
                ),
            },
        ],
        text_format=FourSteps,
    )
    parsed = response.output_parsed
    if parsed is None or len(parsed.steps) != 4:
        raise ValueError("AI không trả về đủ 4 bước; vui lòng thử lại hoặc dùng mẫu.")
    cleaned = [(item.title.strip(), item.deliverable.strip()) for item in parsed.steps]
    if any(not x or not y for x, y in cleaned):
        raise ValueError("AI trả về bước trống.")
    return cleaned
