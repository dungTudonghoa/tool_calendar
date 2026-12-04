# Báo cáo nghiệm thu — Tool Calendar V3 (04/12/2026)

Branch: `feat/chatgpt-human-in-loop`. Scope: migration to vanilla web, private
SQLite, read-only data processing and a ChatGPT Web → human approval handoff.

**Không có Google Calendar/Sheet ghi thật trong quá trình kiểm thử V3.**

## Các tiêu chí và bằng chứng

| Mã | Tiêu chí | Kết quả | Bằng chứng / giới hạn |
| --- | --- | --- | --- |
| C01 | Giao diện HTML, CSS, JS thuần, không cần React/Vite/npm | ĐẠT | `src/tool_calendar/static`, 23 file frontend React cũ đã bỏ khỏi branch; Chrome headless render, HTTP 200 /, /app.js, /style.css |
| C02 | Giữ backend Google OAuth + API an toàn | ĐẠT | Trên cổng thử 8001, `/api/auth/status` trả `connected: true`; POST thiếu header bị chặn HTTP 403 |
| C03 | Calendar → SQLite cục bộ, chỉ đọc | ĐẠT | Đọc thực tế ngày 04/12/2026: 4 lịch, 9 sự kiện; không có lệnh ghi Google |
| C04 | Sheet → SQLite cục bộ, chỉ đọc | ĐẠT CÓ CẢNH BÁO | Đọc 12 dòng trong tab December, giữ nguyên Sheet và cột E; 12 dòng có xung đột diễn giải ngày do locale en_US (xem C12) |
| C05 | Mục tiêu và mẫu Todo đã duyệt lưu SQLite | ĐẠT | Di trú một lần, giữ nguyên JSON gốc; 1 mẫu duyệt trước đã lưu trong SQLite; file SQLite mode 0600 |
| C06 | Xử lý dữ liệu trước khi AI đọc | ĐẠT | Context theo ngày, tối đa 15 sự kiện tác vụ, free slots và tổng hợp 7 ngày; không chứa token/ghi chú Sheet đầy đủ |
| C07 | Giới hạn context/token đầu vào | ĐẠT Ở MỨC KỸ THUẬT | Ví dụ dữ liệu thật: ~3.132 byte JSON; ước tính ~1.044 token theo heuristic (KHÔNG phải số token được model tính thật); ngưỡng mặc định 7 KB |
| C08 | ChatGPT Web truy cập được dữ liệu qua Remote Desktop Commander | ĐẠT THEO LUỒNG ON-DEMAND | ChatGPT Web gọi CLI `bridge context` và `bridge stage` trên Fedora; không cần GPT login trong web local |
| C09 | ChatGPT đề xuất 1–3 việc, đúng 4 Todo/việc | ĐẠT | Đã tạo 1 bản nháp từ sự kiện thật, 4 Todo; có thể xem/chỉnh trên tab ChatGPT, hình ảnh Chrome headless xác nhận |
| C10 | Người dùng duyệt rồi Google mới được ghi | ĐẠT Ở TEST; CHƯA NGHIỆM THU GHI THẬT | Stage không ghi Google; so sánh mô tả sự kiện gốc sau stage: không đổi. Kiểm thử giả lập có stale/duplicate/khóa trạng thái; chưa bấm duyệt ghi Google thật vì chưa có xác nhận của người dùng |
| C11 | Không bắt đăng nhập ChatGPT lại, không API AI trả phí | ĐẠT | AI orchestration qua ChatGPT Web + Remote Desktop tool đã kết nối, website không lưu GPT session và không gọi OpenAI API |
| C12 | Dữ liệu ngày tháng trong Sheet chính xác tuyệt đối | CHƯA ĐẠT Ở NGUỒN | 12 ô hiển thị `1/12/2026`, nhưng en_US serial là 12 Jan 2026. Bộ xử lý cục bộ cảnh báo và suy đoán ngày Dec theo tên tab; **cần người dùng đối chiếu/sửa locale hoặc định dạng tại Google Sheets**, không tự sửa nguồn |
| C13 | Toàn bộ quy trình hoàn thành trong 10 phút | CHƯA XÁC MINH | Cần một lần người dùng thực hiện và đo thời gian thực tế |
| C14 | ChatGPT tự chạy hằng sáng từ riêng nút website, không có chat/plugin | KHÔNG THUỘC PHƯƠNG ÁN ĐÃ CHỌN | ChatGPT Web không phải API của trang local; chế độ hiện tại cần chat và plugin Remote Desktop đang online |
| C15 | Không đổi lịch Google/Sheet ngoài ý muốn | ĐẠT Ở LẦN TRIỂN KHAI | Các lệnh sync V3 chỉ là GET; bản nháp trạng thái `proposed`; sự kiện nguồn còn nguyên. Timer đồng bộ Sheets cũ là quy trình độc lập, không bị V3 chỉnh sửa |

## Kiểm thử tự động và trực quan

- Python: `pytest -q tests` — 70 passed, 1 cảnh báo thư viện test.
- Python: `python -m unittest discover -s tests -q` — 25 passed.
- Vanilla JavaScript: `node --check src/tool_calendar/static/app.js` — PASS (Node chỉ là bộ kiểm tra ở khâu phát triển, **không phải runtime**).
- Browser: Chrome headless trên cổng tạm `8001` — giao diện chính và tab ChatGPT hiển thị, gồm 1 bản nháp chờ duyệt và nút xác nhận riêng.
- HTTP: `/`, `/app.js`, `/style.css`, `/api/health`, `/api/auth/status`, `/api/data/context`, `/api/ai/drafts` — đều trả 200.
- CSRF: POST không có header xác nhận → 403.
- Google: Calendar API và Sheets API đọc thực tế; dữ liệu thật và token không commit Git.

## Hạn chế và quyết định cần người dùng xem xét

1. **Định dạng ngày ở Sheet gốc:** 12 ngày có biểu diễn xung đột. Không nên coi thống kê hiệu suất suy đoán là dữ liệu chuẩn cho đến khi sửa hoặc xác minh nguồn. Cột E không bị chỉnh.
2. **Chưa có một lần xác nhận ghi Google thật qua UI V3.** Đây là giới hạn chủ động để tránh sửa lịch khi chưa được người dùng yêu cầu.
3. **Chưa đo trải nghiệm 10 phút thực tế.** Có thể tối ưu thêm sau một ngày sử dụng.
4. **ChatGPT Web hoạt động như người điều phối theo yêu cầu, không chạy bên trong web hay background.** Nếu muốn tự động hằng ngày cần cơ chế lập lịch/agent riêng và quyền phù hợp.
5. SQLite hiện chỉ dùng quyền file 0600, không mã hóa nội dung database; cần bảo vệ máy Fedora và bản sao lưu.

## Cách thử

- Mở `http://127.0.0.1:8000/#chatgpt` trên máy Fedora.
- Xem bản nháp đang chờ duyệt. Người dùng có thể sửa bốn Todo, sau đó mới quyết định có bấm **Duyệt & ghi Calendar** hay không.
- Nếu muốn một ngày khác, yêu cầu ChatGPT Web: “Dùng Remote Desktop Commander để refresh/context Tool Calendar ngày YYYY-MM-DD rồi gửi tối đa 3 đề xuất, mỗi việc đúng 4 Todo, vào phần chờ duyệt.”
- Không cần mở Terminal cho phần giao diện khi systemd web đang active.


## Xác minh sau khi triển khai cổng chính

Ngày 04/12/2026, Fedora `static.vnpt.vn`:
- `tool-calendar-web.service` đã restart thành công; `127.0.0.1:8000/` trả HTTP 200.
- `/api/health` báo version `0.3.0`; Google OAuth `connected: true`.
- Timer `tool-calendar-sheets-sync.timer` vẫn `active`.
- Tab ChatGPT có **1 bản nháp đang chờ người dùng duyệt** với 4 Todo; mô tả sự kiện Google gốc đã được đọc lại và xác nhận không đổi.
- GitHub Actions của PR #2 (Python + kiểm tra vanilla JavaScript) hoàn thành **success**.
- Nhánh không merge; PR #2 vẫn là Draft để người dùng kiểm tra.
