import { CalendarDays, ChevronLeft, ChevronRight, Plus, Sparkles } from 'lucide-react'
import { api, type CalendarInfo, type Goal, type PlanInput } from '../api'
import { dayHeading, shiftDay, todayVN } from '../date'
import { Empty } from '../components/Heading'
import { ProposalCard } from '../components/ProposalCard'
import { usePlanner } from '../hooks/usePlanner'
import type { Notice } from '../hooks/useWorkspace'
import { copyCalendarText } from '../clipboard'

type Notify = (message: string, kind?: Notice['kind']) => void
type Props = {
  goals: Goal[]; calendars: CalendarInfo[]; connected: boolean; aiAvailable: boolean
  input: PlanInput; change: (input: PlanInput) => void; addGoal: () => void; notify: Notify
}

function DateBar({ input, change }: Pick<Props, 'input' | 'change'>) {
  const setDay = (day: string) => change({ ...input, day })
  return <div className="date-bar">
    <div><CalendarDays size={18} /><strong>{dayHeading(input.day)}</strong>
      {input.day === todayVN() && <span className="date-tag">HÔM NAY</span>}</div>
    <div><button aria-label="Ngày trước" onClick={() => setDay(shiftDay(input.day, -1))}>
      <ChevronLeft size={18} /></button><input aria-label="Chọn ngày" type="date"
        value={input.day} onChange={(e) => setDay(e.target.value || todayVN())} />
      <button aria-label="Ngày sau" onClick={() => setDay(shiftDay(input.day, 1))}>
        <ChevronRight size={18} /></button><button onClick={() => setDay(todayVN())}>Hôm nay</button></div>
  </div>
}
function PlanningPanel({ input, change, generate, loading, count, aiAvailable, connected }: {
  input: PlanInput; change: (input: PlanInput) => void; generate: () => void
  loading: boolean; count: number; aiAvailable: boolean; connected: boolean
}) {
  const update = (key: keyof PlanInput, value: number | boolean) =>
    change({ ...input, [key]: value })
  return <section className="panel">
    <div className="panel-intro"><span className="eyebrow">LẬP KẾ HOẠCH</span>
      <h2>Đề xuất công việc trong ngày</h2>
      <p>Tự tìm khung giờ trống và chia mỗi việc thành bốn bước SMART.</p></div>
    <div className="control-grid">
      <label>Bắt đầu lúc<select value={input.start_hour} onChange={(e) => update('start_hour', +e.target.value)}>
        {Array.from({ length: 24 }, (_, n) => <option key={n} value={n}>{String(n).padStart(2, '0')}:00</option>)}
      </select></label>
      <label>Kết thúc lúc<select value={input.end_hour} onChange={(e) => update('end_hour', +e.target.value)}>
        {Array.from({ length: 24 }, (_, n) => <option key={n} value={n + 1}>{String(n + 1).padStart(2, '0')}:00</option>)}
      </select></label>
      <label>Việc tối đa<select value={input.max_goals} onChange={(e) => update('max_goals', +e.target.value)}>
        {[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n} việc</option>)}
      </select></label>
    </div>
    <label className="ai-control"><div><strong>SMART theo mẫu {input.use_ai ? '+ AI' : ''}</strong>
      <small>{aiAvailable ? 'Bật AI để viết các bước theo ngữ cảnh.' : 'Không cần API key để lập kế hoạch.'}</small>
    </div><input type="checkbox" checked={input.use_ai} disabled={!aiAvailable}
      onChange={(e) => update('use_ai', e.target.checked)} /></label>
    <button className="btn primary full" disabled={!count || loading || input.start_hour >= input.end_hour}
      onClick={generate}><Sparkles size={18} />
      {loading ? 'Đang lập kế hoạch…' : 'Tạo đề xuất cho ngày này'}</button>
    {!connected && <p className="hint-warning">Chưa kết nối Google: đề xuất chưa kiểm tra lịch bận.</p>}
  </section>
}
function CalendarPanel({ calendars, connected, input, change, connect }: {
  calendars: CalendarInfo[]; connected: boolean; input: PlanInput
  change: (input: PlanInput) => void; connect: () => void
}) {
  const writable = calendars.filter((item) => item.writable)
  const toggle = (id: string, selected: boolean) => change({ ...input,
    busy_calendar_ids: selected ? [...input.busy_calendar_ids, id]
      : input.busy_calendar_ids.filter((value) => value !== id),
  })
  return <section className="panel">
    <div className="panel-intro"><span className="eyebrow">ĐỒNG BỘ LỊCH</span>
      <h2>Google Calendar</h2><p>Chọn lịch đích và tránh trùng các lịch hiện có.</p></div>
    {connected ? <>
      <label className="field-label">Lưu vào lịch
        <select value={input.target_calendar_id || ''} onChange={(e) =>
          change({ ...input, target_calendar_id: e.target.value })}>
          {writable.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>
      <h4 className="caps-label">TRÁNH TRÙNG LỊCH VỚI</h4>
      <div className="calendar-list">{calendars.map((item) =>
        <label key={item.id} className="calendar-option">
          <input type="checkbox" checked={input.busy_calendar_ids.includes(item.id)}
            onChange={(e) => toggle(item.id, e.target.checked)} />
          <span className="calendar-dot" style={{ background: item.color }} />{item.name}
        </label>)}</div>
    </> : <div className="connect-box"><CalendarDays size={29} />
      <h3>Kết nối Google Calendar</h3>
      <p>Đọc thời gian bận và ghi checklist sau khi bạn xác nhận.</p>
      <button className="btn light" onClick={connect}>Kết nối ngay</button></div>}
  </section>
}
export function TodayPage({ goals, calendars, connected, aiAvailable, input,
  change, addGoal, notify }: Props) {
  const planner = usePlanner(input, notify)
  const active = goals.filter((goal) => goal.active)
  return <>
    <div className="section-intro"><span className="eyebrow">LỊCH CÔNG VIỆC MỚI</span><h2>Tìm khung giờ trống cho mục tiêu</h2><p>Tạo đề xuất, xem trước và chỉ ghi vào Calendar khi bạn xác nhận.</p></div>
    <DateBar input={input} change={change} />
    <div className="dashboard-grid">
      <PlanningPanel input={input} change={change} generate={() => void planner.generate()}
        loading={planner.generating} count={active.length} aiAvailable={aiAvailable} connected={connected} />
      <CalendarPanel input={input} change={change} calendars={calendars} connected={connected}
        connect={() => window.location.assign('http://127.0.0.1:8000/api/auth/connect')} />
    </div>
    <div className="result-header"><div><span className="eyebrow">LỊCH TRÌNH ĐỀ XUẤT</span>
      <h2>Việc cần hoàn thành</h2><p>Kiểm tra và chỉnh sửa trước khi ghi vào Google Calendar.</p>
    </div><span className="result-chip">{planner.plan ? planner.plan.items.length + ' công việc' : 'Chưa tạo kế hoạch'}</span></div>
    {planner.plan?.skipped.map((msg, i) => <p className="plan-warning" key={i}>{msg}</p>)}
    {!planner.plan || planner.plan.items.length === 0 ?
      <Empty title={planner.plan ? 'Không có khung giờ phù hợp' : 'Một ngày tập trung bắt đầu từ đây'}
        description={planner.plan ? 'Chỉnh lại khung giờ hoặc giảm lượng công việc.'
          : 'Thêm mục tiêu rồi nhấn “Tạo đề xuất” để nhận bốn bước SMART chi tiết.'}
        action={<button className="btn light" onClick={addGoal}><Plus size={16} /> Thêm mục tiêu</button>} /> :
      <div className="proposal-list">{planner.plan.items.map((proposal) =>
        <ProposalCard key={proposal.goal.id} proposal={proposal}
          value={planner.drafts[proposal.goal.id] ?? proposal.description}
          setValue={(value) => planner.setDrafts((old) => ({ ...old, [proposal.goal.id]: value }))}
          saving={planner.savingId === proposal.goal.id}
          saved={planner.saved[proposal.goal.id]}
          connected={connected && !!input.target_calendar_id}
          onCopy={() => void copyCalendarText(planner.drafts[proposal.goal.id] ?? proposal.description)
            .then(() => notify('Đã sao chép Kq và 4 Todo. Hãy dán vào mô tả sự kiện Google Calendar.'))
            .catch((error) => notify((error as Error).message, 'error'))}
          onRemember={() => void api.rememberTodo({
            title: proposal.goal.title,
            description: planner.drafts[proposal.goal.id] ?? proposal.description,
          }).then(() => notify('Đã ghi nhớ mẫu trên máy; không ghi Google Calendar.'))
            .catch((error) => notify((error as Error).message, 'error'))}
          onSave={() => void planner.save(proposal)} />)}</div>}
  </>
}
