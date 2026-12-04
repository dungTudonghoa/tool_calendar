# Tool Calendar — đề xuất công việc hằng ngày theo SMART

Ứng dụng Python + Streamlit để đề xuất công việc trong ngày, chia **mỗi công việc lớn thành đúng 4 TODO SMART** có đầu ra đo lường được, thời lượng và hạn chót, sau đó ghi checklist vào trường **description** của Google Calendar.

## Tính năng v0.1

- Danh sách mục tiêu lớn có ưu tiên (1–5), đầu ra, ước lượng thời gian và hạn chót.
- Lập kế hoạch theo ngày; đọc nhiều lịch để tránh đè lên thời gian bận, không đặt lịch trước giờ hiện tại.
- Tách một mục tiêu thành **4 việc nhỏ**: xác định tiêu chí, chuẩn bị, thực hiện, kiểm tra. Mỗi bước có minh chứng định lượng, thời lượng và hạn chót.
- Xem trước và sửa phần **TODO [ ]** trước khi nhấn nút tạo sự kiện.
- Chọn lịch đích (nên dùng lịch **Tasks**) và chọn các lịch nguồn để nhận biết khoảng bận (ví dụ Meetings, Blocks, Tasks).
- Chọn một sự kiện **đã tồn tại** trên lịch Tasks để tạo 4 TODO ngay trong description, giữ lại ghi chú và không đổi thời gian, tiêu đề, người tham dự.
- Idempotency: gắn mã riêng cho sự kiện do ứng dụng tạo, kiểm tra trùng trước khi tạo; cập nhật sự kiện cũ có kiểm tra xung đột mô tả.
- Chế độ mặc định không mất tiền AI: SMART theo mẫu. Có thể **chủ động bật** OpenAI để viết 4 bước chuyên biệt hơn; không cần AI để sử dụng ứng dụng.
- Mặc định **không ghi gì lên Calendar** khi chỉ xem đề xuất hoặc chạy CLI không có cờ --apply.

> Trường description chỉ chứa checklist **văn bản [ ]**, không đồng bộ trực tiếp với Google Tasks API. Người dùng có thể sửa thành [x] thủ công trong mô tả.

## Cài đặt

Python 3.11 trở lên. Trong máy cá nhân chạy:

    git clone https://github.com/dungTudonghoa/tool_calendar.git
    cd tool_calendar
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -e .

Nếu đang thử tính năng bằng pull request, chuyển sang nhánh feat/daily-smart-planner sau khi clone:

    git checkout feat/daily-smart-planner

Kích hoạt **Google Calendar API** trong Google Cloud Console. Tạo **OAuth Client ID loại Desktop application**, tải JSON về và đặt tên là **credentials.json** tại thư mục project. Thêm tài khoản Google vào **Test users** nếu OAuth consent screen đang ở chế độ Testing. Ứng dụng sẽ xin quyền đọc danh sách lịch và đọc/ghi sự kiện khi người dùng bấm kết nối. Quyền viết nên chỉ cấp trên tài khoản tin cậy.

    streamlit run app.py

Trong trình duyệt, bấm **Kết nối Google Calendar** để đăng nhập OAuth lần đầu. Google token được lưu ở **~/.config/tool_calendar/token.json** với quyền truy cập chỉ dành cho user hiện tại. Dữ liệu công việc lưu riêng ở **data/goals.json**; hai loại tệp này đều được gitignore. Không bao giờ commit **credentials.json**, token hoặc key.

Ứng dụng dùng múi giờ **Asia/Ho_Chi_Minh (UTC+7)**. Nếu tài khoản có các lịch tên Tasks, Blocks và Meetings, hãy chọn lịch **Tasks** làm đích và đánh dấu lịch **Meetings/Blocks/Tasks** để loại trừ thời gian bận.

## Sử dụng

1. Ở tab **Đề xuất ngày**, thêm các công việc lớn (tên, đầu ra, thời lượng, ưu tiên, hạn chót).
2. Chọn ngày, giờ làm việc, lịch dùng để tránh trùng và số lượng việc tối đa. Bấm **Tạo đề xuất**.
3. Xem và chỉnh 4 TODO SMART. Bấm **Ghi vào lịch** cho từng việc muốn tạo.
4. Ở tab **Tạo 4 TODO cho sự kiện đã có**, chọn ngày, lịch nguồn và một sự kiện (ví dụ một sự kiện đã được tạo trong Tasks); xem trước rồi **Xác nhận cập nhật description**. Chỉ mô tả bị thay đổi.

**Ví dụ nội dung description**

    [TOOL_CALENDAR:SMART:BEGIN]
    MỤC TIÊU LỚN: Chuẩn bị báo cáo chuyên đề
    ĐẦU RA CẦN ĐẠT: 01 bản báo cáo 5 trang

    TODO — 4 BƯỚC SMART
    [ ] 1/4. Xác định 3 tiêu chí hoàn thành...
        Đo lường / minh chứng: 01 checklist gồm 3 tiêu chí
        Khả thi: 20 phút | Hạn chót: 09:20 07/12/2026
    ...
    [TOOL_CALENDAR:SMART:END]

## CLI và triển khai tự động sau này

Công cụ hỗ trợ CLI. Xem thử không kết nối Google:

    python -m tool_calendar.cli --offline --date 2026-12-07

Xem thử lịch thật (cần OAuth đã kết nối qua giao diện):

    python -m tool_calendar.cli --date 2026-12-07 --calendar-id "ID_LICH_TASKS" --busy-calendars "primary,ID_LICH_BLOCKS"

Chỉ **khi chủ động muốn tạo sự kiện**, thêm cờ --apply. Lệnh này phù hợp để chạy qua cron hoặc systemd timer trên máy đã xác thực OAuth, sau khi kiểm tra lịch và thiết lập khoảng thời gian. **Chưa kích hoạt lịch chạy tự động** trong bản này; không đẩy token OAuth lên GitHub Actions.

## Tùy chọn AI

    pip install -e ".[ai]"
    export OPENAI_API_KEY="YOUR_API_KEY"
    export OPENAI_MODEL="gpt-4o-mini"
    streamlit run app.py

Khi chọn chế độ AI, ứng dụng gửi **tên công việc, đầu ra và thời lượng** lên OpenAI API để đề xuất đúng 4 bước; không gửi toàn bộ Google Calendar. OpenAI API tính phí riêng theo tài khoản API. Nếu không có API key, dùng chế độ SMART mẫu.

## Kiểm thử

    python -m unittest discover -s tests -v

Các kiểm thử offline bao gồm đúng 4 bước, tổng thời lượng, hạn chót, xung đột, ưu tiên, trùng sự kiện, bảo toàn ghi chú và kiểm tra trước khi cập nhật.

## Giới hạn bản đầu

- Mục tiêu được lưu trong JSON ở máy đang chạy, chưa có nhiều người dùng hoặc đồng bộ backlog đa thiết bị.
- Mỗi việc lớn chiếm **một khung giờ liên tục**, 4 bước nằm trong description, chưa chia thành 4 sự kiện riêng.
- Chưa có quy tắc tự chia công việc lớn thành nhiều ngày và chưa tích hợp Google Tasks API.
- OAuth loại Desktop và Streamlit được thiết kế cho máy cá nhân đáng tin cậy; **không** công khai ứng dụng ra Internet khi chưa bổ sung xác thực người dùng và xử lý phiên.
- Chưa thay thế hệ thống tác vụ hoặc sự kiện của Google Calendar hiện hữu, và không tự tạo lịch mới nếu người dùng chưa bấm ghi.

## Tài liệu chính thức

- Google Calendar Python quickstart: https://developers.google.com/workspace/calendar/api/quickstart/python
- Calendar API events.list: https://developers.google.com/workspace/calendar/api/v3/reference/events/list
- Calendar API events.insert: https://developers.google.com/workspace/calendar/api/v3/reference/events/insert
- OpenAI Structured Outputs: https://developers.openai.com/api/docs/guides/structured-outputs
