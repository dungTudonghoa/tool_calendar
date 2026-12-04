// Plain browser ES module. No npm, React, Vite or AI API credentials.
const $ = (id) => document.getElementById(id);
const state = { connected: false, calendars: [], goals: [], events: [],
  event: null, eventPreview: null, plan: null, drafts: [], context: null };
const dayInput = $('day-input');

function isoToday() {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone: 'Asia/Ho_Chi_Minh',
    year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(new Date());
  const val = Object.fromEntries(parts.map(p => [p.type, p.value]));
  return val.year + '-' + val.month + '-' + val.day;
}
dayInput.value = isoToday();

function n(tag, cls = '', text = '') {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== '') e.textContent = String(text);
  return e;
}
function clear(node) { node.replaceChildren(); }
function paragraph(text, cls = 'muted') { return n('p', cls, text); }
function localTime(s) {
  if (!s) return '—';
  const time = new Date(s);
  return Number.isNaN(time.valueOf()) ? String(s) :
    time.toLocaleTimeString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh',
      hour: '2-digit', minute: '2-digit' });
}
function alertUser(message, error = false) {
  const target = $('notice');
  target.textContent = message;
  target.classList.toggle('error', error);
  target.hidden = false;
}
async function request(path, method = 'GET', payload = undefined) {
  const response = await fetch(path, { method, cache: 'no-store',
    headers: { ...(method !== 'GET' ? { 'X-Tool-Calendar-Request': '1',
      'Content-Type': 'application/json' } : {}) },
    ...(method !== 'GET' ? { body: JSON.stringify(payload ?? {}) } : {}) });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(
    typeof body.detail === 'string' ? body.detail : 'Không thể thực hiện yêu cầu.');
  return body;
}
async function run(action) {
  try { await action(); }
  catch (error) { alertUser(error.message || 'Có lỗi xảy ra', true); }
}
const post = (path, body) => request(path, 'POST', body);
const patch = (path, body) => request(path, 'PATCH', body);
const enc = encodeURIComponent;

function tab(name) {
  document.querySelectorAll('[data-panel]').forEach(panel =>
    { panel.hidden = panel.dataset.panel !== name; });
  document.querySelectorAll('[data-tab]').forEach(button =>
    button.classList.toggle('active', button.dataset.tab === name));
}
const tabs = new Set(['existing', 'planning', 'chatgpt', 'data', 'learning']);
document.querySelectorAll('[data-tab]').forEach(btn =>
  btn.addEventListener('click', () => {
    window.location.hash = btn.dataset.tab;
    tab(btn.dataset.tab);
  }));
window.addEventListener('hashchange', () => {
  const name = window.location.hash.slice(1);
  if (tabs.has(name)) tab(name);
});
if (tabs.has(window.location.hash.slice(1))) tab(window.location.hash.slice(1));

function selectedCalendar() { return $('calendar-select').value; }
function renderCalendars() {
  const box = $('calendar-select');
  const prev = box.value;
  clear(box);
  for (const c of state.calendars.filter(c => c.writable)) {
    const opt = n('option', '', c.name);
    opt.value = c.id;
    box.append(opt);
  }
  const preferred = state.calendars.find(c => c.writable && c.name.toLowerCase() === 'tasks');
  const valid = [...box.options].some(opt => opt.value === prev);
  box.value = valid ? prev : (preferred?.id || box.options[0]?.value || '');
}
function renderEvents() {
  renderFeedbackChoices();
  const box = $('event-list'); clear(box);
  const rows = state.events.filter(e => !e.all_day && e.start && e.end)
    .sort((a, b) => Date.parse(a.start) - Date.parse(b.start));
  if (!rows.length) { box.append(paragraph('Chưa có sự kiện có giờ trong ngày này.')); return; }
  for (const event of rows) {
    const b = n('button', 'event-item' + (state.event?.id === event.id ? ' active' : ''));
    b.type = 'button';
    b.append(n('span', 'event-time', localTime(event.start) + '–' + localTime(event.end)));
    b.append(n('strong', '', event.summary));
    b.addEventListener('click', () => selectEvent(event));
    box.append(b);
  }
}
function selectEvent(event) {
  state.event = event;
  state.eventPreview = null;
  $('event-selected').textContent = event.summary;
  $('event-outcome').value = event.summary.replace(/^\[SMART\]\s*/i, '');
  $('event-review').hidden = true;
  renderEvents();
}
async function loadEvents() {
  if (!state.connected || !selectedCalendar()) {
    state.events = []; state.event = null; renderEvents(); return;
  }
  const result = await request('/api/calendar/events?calendar_id=' +
    enc(selectedCalendar()) + '&day=' + enc(dayInput.value));
  state.events = result.items || [];
  const previous = state.events.find(e => e.id === state.event?.id);
  state.event = previous || null;
  renderEvents();
  if (previous) selectEvent(previous);
  else {
    $('event-selected').textContent = 'Chọn một sự kiện ở cột bên trái';
    $('event-review').hidden = true;
  }
}
async function previewEvent() {
  if (!state.event) throw new Error('Hãy chọn một sự kiện trước.');
  const outcome = $('event-outcome').value.trim();
  if (!outcome) throw new Error('Hãy nhập Kq cần đạt.');
  const preview = await post('/api/calendar/enrich-preview', {
    calendar_id: selectedCalendar(), event_id: state.event.id,
    outcome, use_ai: false,
  });
  state.eventPreview = preview;
  $('event-draft').value = preview.block;
  $('event-suggestion-source').textContent =
    'Nguồn gợi ý: ' + (preview.suggestion_source || 'Mẫu theo loại việc');
  $('event-review').hidden = false;
}
function confirmWrite(message) { return window.confirm(message); }
async function rememberEvent() {
  if (!state.eventPreview || !state.event) return;
  await post('/api/suggestions/remember', { title: state.event.summary,
    description: $('event-draft').value });
  alertUser('Đã ghi nhớ mẫu riêng trên máy. Google Calendar chưa thay đổi.');
}
async function applyEvent() {
  if (!state.eventPreview || !state.event) return;
  if (!confirmWrite('Xác nhận cập nhật mô tả sự kiện trên Google Calendar?')) return;
  const r = await post('/api/calendar/enrich', {
    calendar_id: selectedCalendar(), event_id: state.event.id,
    expected_description: state.eventPreview.expected_description,
    block: $('event-draft').value });
  alertUser('Đã ghi nội dung vào Calendar thành công.');
  $('event-review').hidden = true;
  state.eventPreview = null;
  await loadEvents();
}
async function copyText(text) {
  if (!navigator.clipboard?.writeText) throw new Error('Trình duyệt chưa hỗ trợ copy tự động.');
  await navigator.clipboard.writeText(text);
  alertUser('Đã sao chép nội dung.');
}

function renderGoals() {
  const box = $('goal-list'); clear(box);
  if (!state.goals.length) { box.append(paragraph('Chưa có mục tiêu cục bộ.')); return; }
  for (const goal of state.goals) {
    const row = n('div', 'goal-item');
    const left = n('div');
    left.append(n('strong', '', goal.title));
    left.append(n('small', '', goal.estimated_minutes + ' phút · Ưu tiên ' + goal.priority));
    const remove = n('button', '', 'Xóa');
    remove.type = 'button';
    remove.addEventListener('click', () => run(async () => {
      if (!confirmWrite('Xóa mục tiêu cục bộ? Sự kiện Google Calendar không bị xóa.')) return;
      await request('/api/goals/' + enc(goal.id), 'DELETE');
      await loadGoals();
    }));
    row.append(left, remove); box.append(row);
  }
}
async function loadGoals() {
  state.goals = (await request('/api/goals')).items;
  renderGoals();
}
async function addGoal(ev) {
  ev.preventDefault();
  const goal = await post('/api/goals', {
    title: $('goal-title').value.trim(), outcome: $('goal-outcome').value.trim(),
    estimated_minutes: +$('goal-minutes').value, priority: +$('goal-priority').value });
  $('goal-form').reset();
  await loadGoals();
  alertUser('Đã thêm mục tiêu: ' + goal.title);
}
function proposalCard(item) {
  const card = n('div', 'plan-card');
  card.append(n('h4', '', item.goal.title));
  card.append(paragraph(localTime(item.start) + '–' + localTime(item.end) +
    ' · ' + (item.suggestion_source || 'Mẫu tự động')));
  const edit = n('textarea');
  edit.value = item.description;
  edit.setAttribute('aria-label', 'Chỉnh 4 Todo cho ' + item.goal.title);
  const actions = n('div', 'actions');
  const copy = n('button', 'button subtle', 'Sao chép');
  copy.addEventListener('click', () => run(() => copyText(edit.value)));
  const remember = n('button', 'button subtle', 'Ghi nhớ mẫu');
  remember.addEventListener('click', () => run(async () => {
    await post('/api/suggestions/remember', {
      title: item.goal.title, description: edit.value });
    alertUser('Đã ghi nhớ mẫu, chưa ghi Google Calendar.');
  }));
  const save = n('button', 'button primary', 'Duyệt & tạo Calendar');
  save.addEventListener('click', () => run(async () => {
    if (!selectedCalendar()) throw new Error('Chưa chọn lịch đích.');
    if (!confirmWrite('Tạo sự kiện mới trên Google Calendar?')) return;
    const result = await post('/api/calendar/events', {
      calendar_id: selectedCalendar(), goal_id: item.goal.id, start: item.start,
      description: edit.value, busy_calendar_ids: state.calendars
        .filter(c => c.selected).map(c => c.id) });
    save.disabled = true; save.textContent = '✓ Đã tạo';
    alertUser('Google Calendar đã tạo sự kiện' + (result.url ? '.' : '.'));
  }));
  actions.append(copy, remember, save);
  card.append(edit, actions);
  return card;
}
function renderPlans(response) {
  const box = $('plan-results'); clear(box);
  if (!response.items?.length) {
    box.append(paragraph('Không có khung giờ phù hợp hoặc chưa thêm mục tiêu.'));
  } else {
    for (const item of response.items) box.append(proposalCard(item));
  }
  for (const skip of response.skipped || []) box.append(paragraph(skip));
}
async function generatePlan() {
  const response = await post('/api/plan', {
    day: dayInput.value,
    start_hour: +$('start-hour').value, end_hour: +$('end-hour').value,
    max_goals: +$('max-goals').value,
    busy_calendar_ids: state.calendars.filter(c => c.selected).map(c => c.id),
    target_calendar_id: selectedCalendar() || null, use_ai: false });
  state.plan = response;
  renderPlans(response);
  alertUser('Đã gợi ý ' + response.items.length + ' việc; chưa ghi Google.');
}

function renderDrafts() {
  const box = $('drafts-list'); clear(box);
  $('draft-count').textContent = String(state.drafts.length);
  if (!state.drafts.length) {
    box.append(paragraph('Chưa có bản nháp ChatGPT nào chờ bạn duyệt.')); return;
  }
  for (const draft of state.drafts) {
    const card = n('article', 'draft-card');
    card.append(n('span', 'kind', draft.kind === 'existing' ?
      'Cập nhật sự kiện đã có' : 'Tạo sự kiện mới'));
    card.append(n('h4', '', draft.title));
    card.append(paragraph(localTime(draft.start_at) + '–' + localTime(draft.end_at) +
      ' · ' + draft.day));
    const textarea = n('textarea');
    textarea.value = draft.description;
    textarea.setAttribute('aria-label', 'Chỉnh mô tả đề xuất');
    const actions = n('div', 'actions');
    const copy = n('button', 'button subtle', 'Sao chép');
    copy.addEventListener('click', () => run(() => copyText(textarea.value)));
    const approve = n('button', 'button primary', '✓ Duyệt & ghi Calendar');
    approve.addEventListener('click', () => run(async () => {
      if (!confirmWrite('Bạn xác nhận cho phép ' +
        (draft.kind === 'existing' ? 'sửa mô tả sự kiện' : 'tạo sự kiện mới') +
        ' trên Google Calendar?')) return;
      if (textarea.value !== draft.description) {
        await patch('/api/ai/drafts/' + enc(draft.id), {
          description: textarea.value });
      }
      approve.disabled = true;
      try {
        await post('/api/ai/drafts/' + enc(draft.id) + '/apply', {});
        alertUser('Đã ghi Calendar sau khi bạn xác nhận.');
        await loadDrafts();
        await loadEvents();
      } catch (error) {
        approve.disabled = false;
        throw error;
      }
    }));
    const reject = n('button', 'button subtle', 'Không chọn gợi ý');
    reject.addEventListener('click', () => run(async () => {
      if (!confirmWrite('Bỏ đề xuất này? Không có thao tác ghi Google.')) return;
      await post('/api/ai/drafts/' + enc(draft.id) + '/dismiss', {});
      alertUser('Đã bỏ đề xuất. Lựa chọn này được ghi nhớ để thống kê.');
      await Promise.all([loadDrafts(), loadLearning()]);
    }));
    actions.append(copy, reject, approve);
    card.append(textarea, actions); box.append(card);
  }
}
async function loadDrafts() {
  const response = await request('/api/ai/drafts?day=' + enc(dayInput.value));
  state.drafts = response.items || [];
  renderDrafts();
}
async function loadContext() {
  state.context = await request('/api/data/context?day=' + enc(dayInput.value));
  $('context-preview').textContent = JSON.stringify(state.context, null, 2);
}
async function refreshData() {
  const result = await post('/api/data/refresh', { day: dayInput.value });
  $('data-status').textContent = 'Google Calendar: ' +
    result.calendar.events_cached + ' sự kiện / ' + result.calendar.calendars +
    ' lịch.\nGoogle Sheets: ' + result.sheet.rows_cached +
    ' dòng được lưu vào SQLite.' +
    (result.sheet.date_locale_mismatches_inferred ?
      '\n⚠ ' + result.sheet.date_locale_mismatches_inferred +
      ' dòng có ngày không khớp locale; cần kiểm tra Sheet gốc.' : '');
  await loadContext();
  alertUser('Đã đọc và lưu dữ liệu vào SQLite. Không có thao tác ghi Google.');
}
async function startDay() {
  if (!state.connected) throw new Error('Hãy kết nối tài khoản Google trước.');
  $('start-day').disabled = true;
  try {
    const report = await post('/api/data/refresh', { day: dayInput.value });
    await Promise.all([loadEvents(), loadGoals(), loadContext(), loadDrafts(), loadLearning()]);
    window.location.hash = 'existing';
    tab('existing');
    const warning = report.sheet?.date_locale_mismatches_inferred ?
      ' Có cảnh báo định dạng ngày Google Sheets, xem tab Dữ liệu.' : '';
    alertUser('Đã đọc ' + report.calendar.events_cached +
      ' sự kiện và ' + (report.sheet?.rows_cached ?? 0) +
      ' dòng Sheets. Chọn việc cần làm hoặc dùng ChatGPT đề xuất.' + warning);
  } finally {
    $('start-day').disabled = false;
  }
}

async function copyAiPrompt() {
  const prompt = 'Dùng Remote Desktop Commander trên Fedora, trong repo ' +
    'tool_calendar, chạy bridge refresh và bridge context cho ngày ' +
    dayInput.value + '. Đọc cả learning lessons trong context, ' +
    'chọn tối đa 3 công việc có căn cứ, chia mỗi việc thành đúng 4 Todo ngắn, ' +
    'rồi dùng bridge stage lưu thành bản nháp chờ tôi duyệt trên Tool Calendar. ' +
    'Không tự sửa Google Calendar hoặc Google Sheets. ' +
    'Nêu rõ nguồn dữ liệu thiếu và mọi cảnh báo chất lượng.';
  await copyText(prompt);
}

function renderFeedbackChoices() {
  const box = $('feedback-event');
  if (!box) return;
  const selected = box.value;
  clear(box);
  const empty = n('option', '', 'Chọn sự kiện…');
  empty.value = '';
  box.append(empty);
  for (const event of state.events.filter(e => !e.all_day && e.start && e.end)) {
    const option = n('option', '', localTime(event.start) + ' · ' + event.summary);
    option.value = event.id;
    box.append(option);
  }
  if ([...box.options].some(o => o.value === selected)) box.value = selected;
}

function renderLearnedPattern(item) {
  const card = n('div', 'plan-card pattern-card');
  card.append(n('h4', '', item.example_title));
  const badges = n('div', 'pattern-meta');
  badges.append(n('span', 'pattern-tag', item.category));
  badges.append(n('span', 'pattern-tag' + (item.eligible ? ' ready' : ''),
    item.eligible ? 'Đủ bằng chứng' : item.disabled ? 'Đã tắt' : 'Chưa đủ bằng chứng'));
  badges.append(n('span', 'pattern-tag',
    item.positive_count + '/' + item.observed_count + ' lần đạt & hữu ích'));
  card.append(badges);
  const lines = n('ol');
  for (const step of item.steps) lines.append(n('li', '', step));
  card.append(lines);
  const toggle = n('button', 'button subtle',
    item.disabled ? 'Bật lại mẫu' : 'Tạm tắt mẫu này');
  toggle.addEventListener('click', () => run(async () => {
    await patch('/api/learning/patterns/' + enc(item.fingerprint),
      { disabled: !item.disabled });
    alertUser(item.disabled ? 'Đã kích hoạt lại mẫu.' :
      'Đã tạm tắt mẫu học; các đánh giá được giữ lại.');
    await loadLearning();
  }));
  card.append(toggle);
  return card;
}

async function loadLearning() {
  const [summary, feedback] = await Promise.all([
    request('/api/learning/summary'),
    request('/api/learning/feedback'),
  ]);
  $('learning-summary').textContent =
    summary.feedback_count + ' đánh giá đã ghi · ' +
    summary.completed_count + ' việc đạt · ' +
    summary.ready_patterns + ' mẫu đủ bằng chứng.\n' +
    (Object.keys(summary.issue_counts).length ?
      'Khó khăn: ' + Object.entries(summary.issue_counts)
        .map(([reason, count]) => reason + ': ' + count).join(', ') :
      'Chưa có khó khăn lặp lại được ghi nhận.') +
    '\nChỉ học khi có ít nhất 3 đánh giá, 75% vừa đạt vừa hữu ích.' +
    (summary.duration_hints.length ?
      '\nƯớc lượng: ' + summary.duration_hints.map(x =>
        x.category + ' thực tế ≈ ' + x.median_actual_to_planned +
        ' × thời gian dự kiến (' + x.samples + ' lần)').join('; ') : '') +
    (summary.priority_hints.length ?
      '\nTần suất duyệt: ' + summary.priority_hints.map(x =>
        x.category + ': ' + Math.round(x.approval_rate * 100) + '%').join('; ') : '');
  const patterns = $('learning-patterns'); clear(patterns);
  if (!summary.patterns.length) {
    patterns.append(paragraph('Chưa có mẫu học. Hãy đánh giá công việc đã thực hiện.'));
  } else {
    for (const item of summary.patterns) patterns.append(renderLearnedPattern(item));
  }
  const history = $('learning-history'); clear(history);
  if (!feedback.items.length) {
    history.append(paragraph('Chưa có phản hồi nào.'));
  }
  for (const item of feedback.items) {
    const row = n('div', 'history-entry');
    const left = n('div');
    left.append(n('strong', '', item.title));
    left.append(n('small', '', item.day + ' · ' + item.result +
      ' · Todo: ' + item.todo_quality +
      (item.actual_minutes !== null ? ' · thực tế ' + item.actual_minutes + ' phút' : '')));
    const remove = n('button', 'button small subtle', 'Xóa đánh giá');
    remove.addEventListener('click', () => run(async () => {
      if (!confirmWrite('Xóa đánh giá này và tính lại các mẫu đã học?')) return;
      await request('/api/learning/feedback/' + enc(item.id), 'DELETE');
      alertUser('Đã xóa đánh giá và tính lại mức tin cậy.');
      await loadLearning();
    }));
    row.append(left, remove); history.append(row);
  }
  const decisions = $('learning-decisions'); clear(decisions);
  if (!summary.recent_decisions.length) {
    decisions.append(paragraph('Chưa có lựa chọn ChatGPT được lưu.'));
  }
  for (const item of summary.recent_decisions) {
    const row = n('div', 'history-entry');
    const left = n('div');
    left.append(n('strong', '', item.title));
    left.append(n('small', '', item.decision === 'approved' ?
      'Bạn đã duyệt' : 'Bạn đã bỏ qua'));
    const undo = n('button', 'button small subtle', 'Bỏ tín hiệu học');
    undo.addEventListener('click', () => run(async () => {
      if (!confirmWrite('Xóa tín hiệu học từ lựa chọn này? Không hoàn tác Calendar.')) return;
      await request('/api/learning/decisions/' + enc(item.draft_id), 'DELETE');
      await loadLearning();
      alertUser('Đã xóa tín hiệu học từ lựa chọn.');
    }));
    row.append(left, undo);
    decisions.append(row);
  }
}

async function submitFeedback(event) {
  event.preventDefault();
  const eventId = $('feedback-event').value;
  if (!eventId) throw new Error('Hãy chọn một sự kiện đã diễn ra.');
  const min = $('feedback-minutes').value.trim();
  await post('/api/learning/feedback', {
    calendar_id: selectedCalendar(), event_id: eventId, day: dayInput.value,
    result: $('feedback-result').value, todo_quality: $('feedback-quality').value,
    reason: $('feedback-reason').value,
    actual_minutes: min === '' ? null : Number(min),
  });
  alertUser('Đã lưu đánh giá vào SQLite. Google Calendar/Sheets không thay đổi.');
  await Promise.all([loadLearning(), loadContext()]);
}

function selectYesterday() {
  const [year, month, day] = dayInput.value.split('-').map(Number);
  const value = new Date(Date.UTC(year, month - 1, day) - 86400000);
  dayInput.value = value.toISOString().slice(0, 10);
  dayInput.dispatchEvent(new Event('change'));
}

async function init() {
  const [auth, calendar, sheet] = await Promise.all([
    request('/api/auth/status'), request('/api/calendars').catch(() => ({ items: [] })),
    request('/api/sheets/status').catch(() => null),
  ]);
  state.connected = auth.connected;
  state.calendars = calendar.items || [];
  $('connection-dot').classList.toggle('connected', state.connected);
  $('connection-status').textContent = state.connected ?
    'Google đã kết nối' : 'Chưa kết nối Google';
  if (!state.connected) {
    const link = n('a', '', 'Kết nối Google ↗');
    link.href = '/api/auth/connect';
    document.querySelector('.sidebar-bottom').append(link);
  }
  if (sheet?.sheet_url) $('sheet-link').href = sheet.sheet_url;
  renderCalendars();
  await Promise.allSettled([loadGoals(), loadEvents(), loadDrafts(), loadContext(), loadLearning()]);
}
$('event-preview').addEventListener('click', () => run(previewEvent));
$('event-copy').addEventListener('click', () => run(() => copyText($('event-draft').value)));
$('event-remember').addEventListener('click', () => run(rememberEvent));
$('event-apply').addEventListener('click', () => run(applyEvent));
$('reload-events').addEventListener('click', () => run(loadEvents));
$('goal-form').addEventListener('submit', ev => run(() => addGoal(ev)));
$('plan-btn').addEventListener('click', () => run(generatePlan));
$('refresh-drafts').addEventListener('click', () => run(loadDrafts));
$('refresh-data').addEventListener('click', () => run(refreshData));
$('context-copy').addEventListener('click', () => run(() =>
  copyText(JSON.stringify(state.context || {}))));
$('calendar-select').addEventListener('change', () => run(async () => {
  state.event = null; await loadEvents();
}));
dayInput.addEventListener('change', () => run(async () => {
  state.event = null;
  $('plan-results').replaceChildren();
  await Promise.allSettled([loadEvents(), loadDrafts(), loadContext()]);
}));
$('start-day').addEventListener('click', () => run(startDay));
$('copy-ai-prompt').addEventListener('click', () => run(copyAiPrompt));
$('feedback-form').addEventListener('submit', ev => run(() => submitFeedback(ev)));
$('feedback-yesterday').addEventListener('click', selectYesterday);
$('learning-reload').addEventListener('click', () => run(loadLearning));
$('reload').addEventListener('click', () => run(init));
run(init);
