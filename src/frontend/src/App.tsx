import { useEffect, useState } from 'react'
import { ArrowRight, CalendarClock, RefreshCw } from 'lucide-react'
import { api, type PlanInput, type SheetsStatus } from './api'
import { todayVN } from './date'
import { Layout } from './components/Layout'
import { GoalDialog } from './components/GoalDialog'
import { GoalQueue } from './components/GoalQueue'
import { useWorkspace } from './hooks/useWorkspace'
import { TodayPage } from './pages/TodayPage'
import { EventsPage } from './pages/EventsPage'

type Mode = 'existing' | 'planning'

function SyncStrip({ value, refresh }: { value: SheetsStatus | null; refresh: () => void }) {
  return <section className="sync-strip">
    <div className="sync-icon"><CalendarClock size={20} /></div>
    <div className="sync-copy"><strong>Google Calendar → Google Sheets</strong>
      <p>{!value ? 'Đang kiểm tra cấu hình đồng bộ…'
        : !value.configured ? 'Chưa cấu hình Google Sheet đích trên máy.'
        : value.last_synced_date ? 'Ngày đồng bộ gần nhất: ' + value.last_synced_date
        : 'Đã cấu hình Sheet; chưa ghi nhận lần đồng bộ thành công.'}</p>
      <small>Chế độ tự động: 00:10 ngày hôm sau, chỉ khi timer trên máy được bật.
        Chỉ cần bạn nhập cột Hiệu suất (E); F/G dùng công thức. Đồng bộ không chứng minh công việc đã hoàn thành.</small>
    </div>
    <button className="icon-close" title="Kiểm tra lại" aria-label="Làm mới trạng thái Sheets"
      onClick={refresh}><RefreshCw size={18} /></button>
  </section>
}

export default function App() {
  const workspace = useWorkspace()
  const [mode, setMode] = useState<Mode>('existing')
  const [showDialog, setShowDialog] = useState(false)
  const [sheets, setSheets] = useState<SheetsStatus | null>(null)
  const [input, setInput] = useState<PlanInput>({
    day: todayVN(), start_hour: 8, end_hour: 18, max_goals: 3,
    use_ai: false, target_calendar_id: null, busy_calendar_ids: [],
  })
  const refreshSheets = () => { void api.sheetsStatus().then(setSheets).catch(() => setSheets(null)) }
  useEffect(() => { refreshSheets() }, [])
  useEffect(() => {
    if (!workspace.calendars.length) return
    setInput((old) => ({
      ...old,
      target_calendar_id: old.target_calendar_id ||
        workspace.calendars.find((c) => c.writable && c.name.toLowerCase() === 'tasks')?.id ||
        workspace.calendars.find((c) => c.writable)?.id || null,
      busy_calendar_ids: old.busy_calendar_ids.length ? old.busy_calendar_ids :
        workspace.calendars.filter((c) => c.selected && !/holiday|ngày lễ|2025/i.test(c.name))
          .map((c) => c.id),
    }))
  }, [workspace.calendars])

  return <Layout connected={workspace.connected} sheetUrl={sheets?.sheet_url || null}
    notice={workspace.notice} dismiss={() => workspace.setNotice(null)}>
    <section className="assistant-hero">
      <span className="eyebrow">TRỢ LÝ SMART · MIỄN PHÍ, CHẠY CỤC BỘ</span>
      <h1>Gợi ý công việc. <span>Thực hiện trên Google.</span></h1>
      <p>Bạn tiếp tục quản lý lịch trên Google Calendar và theo dõi kết quả trong Google Sheets.
        Công cụ gợi ý 4 TODO SMART để bạn chỉnh sửa và sao chép vào Calendar, hoặc xác nhận ghi trực tiếp.</p>
    </section>
    <div className="mode-switch" role="group" aria-label="Chọn thao tác">
      <button className={mode === 'existing' ? 'selected' : ''} aria-pressed={mode === 'existing'}
        onClick={() => setMode('existing')}>Gợi ý cho sự kiện đã có <ArrowRight size={15} /></button>
      <button className={mode === 'planning' ? 'selected' : ''} aria-pressed={mode === 'planning'}
        onClick={() => setMode('planning')}>Đề xuất lịch cho việc mới <ArrowRight size={15} /></button>
    </div>
    {workspace.loading ? <p className="loading-state">Đang kết nối không gian làm việc…</p> :
      mode === 'existing'
        ? <EventsPage calendars={workspace.calendars} connected={workspace.connected}
          calendarId={input.target_calendar_id || ''}
          setCalendarId={(id) => setInput((old) => ({ ...old, target_calendar_id: id }))}
          day={input.day} setDay={(day) => setInput((old) => ({ ...old, day }))}
          useAI={false} notify={workspace.notify} />
        : <><TodayPage goals={workspace.goals} calendars={workspace.calendars}
          connected={workspace.connected} aiAvailable={false}
          input={input} change={setInput} notify={workspace.notify}
          addGoal={() => setShowDialog(true)} />
          <GoalQueue goals={workspace.goals} add={() => setShowDialog(true)}
            toggle={(g) => void workspace.toggleGoal(g)}
            remove={(g) => void workspace.removeGoal(g)} /></>}
    <SyncStrip value={sheets} refresh={refreshSheets} />
    {showDialog && <GoalDialog close={() => setShowDialog(false)} save={workspace.addGoal} />}
  </Layout>
}
