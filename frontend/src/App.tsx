import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  Activity, ArrowRight, ArrowUpRight, BookOpenText, CalendarCheck2,
  CalendarDays, Check, CheckCheck, CheckCircle2, ChevronLeft, ChevronRight,
  Circle, Clock3, CloudOff, ExternalLink, FileCheck2, FolderKanban,
  LayoutDashboard, ListChecks, LoaderCircle, MoreHorizontal, Plus,
  RefreshCw, Settings2, ShieldCheck, Sparkles, Target, Trash2, X,
  Zap,
} from 'lucide-react'
import { api, type CalendarEvent, type CalendarInfo, type EnrichPreview,
  type Goal, type GoalInput, type PlanResponse, type Proposal } from './api'
import { dayHeading, minutesLabel, shiftDay, timeVN, todayVN } from './date'

type Section = 'today' | 'goals' | 'events' | 'settings'
type Toast = { message: string; tone: 'ok' | 'error' } | null

const navigation = [
  { key: 'today', title: 'Tổng quan hôm nay', Icon: LayoutDashboard },
  { key: 'goals', title: 'Công việc lớn', Icon: FolderKanban },
  { key: 'events', title: 'SMART cho sự kiện', Icon: ListChecks },
  { key: 'settings', title: 'Kết nối & cài đặt', Icon: Settings2 },
] as const

const priorityLabel = ['', 'Rất thấp', 'Thấp', 'Trung bình', 'Cao', 'Rất cao']

function StatCard({ icon: Icon, number, label, hint, accent }:
  { icon: typeof Target; number: string | number; label: string; hint: string; accent: string }) {
  return (
    <div className="stat-card">
      <span className={'stat-icon ' + accent}><Icon size={19} strokeWidth={1.9} /></span>
      <div className="stat-number">{number}</div>
      <div className="stat-label">{label}</div>
      <div className="stat-hint">{hint}</div>
    </div>
  )
}

function ButtonSpinner() {
  return <LoaderCircle className="spin" size={17} />
}

function EmptyState({ title, description, action }:
  { title: string; description: string; action?: React.ReactNode }) {
  return (
    <div className="empty-state">
      <div className="empty-visual"><ListChecks size={27} strokeWidth={1.6} /></div>
      <h3>{title}</h3><p>{description}</p>
      {action}
    </div>
  )
}

function NewGoalModal({ onClose, onSave, saving }:
  { onClose: () => void; onSave: (goal: GoalInput) => Promise<void>; saving: boolean }) {
  const [title, setTitle] = useState('')
  const [outcome, setOutcome] = useState('')
  const [duration, setDuration] = useState(120)
  const [priority, setPriority] = useState(3)
  const [deadline, setDeadline] = useState('')
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    await onSave({
      title: title.trim(), outcome: outcome.trim(), estimated_minutes: duration,
      priority, deadline: deadline || null,
    })
  }
  return (
    <div className="modal-backdrop" onMouseDown={(event) => {
      if (event.target === event.currentTarget) onClose()
    }}>
      <div className="modal-panel" role="dialog" aria-modal="true" aria-labelledby="goal-title">
        <div className="modal-heading">
          <div className="modal-icon"><Target size={20} /></div>
          <button className="icon-button" onClick={onClose} aria-label="Đóng"><X size={19} /></button>
        </div>
        <h2 id="goal-title">Thêm công việc lớn</h2>
        <p className="muted">Xác định rõ kết quả. Hệ thống sẽ chia thành 4 bước SMART.</p>
        <form onSubmit={(e) => void submit(e)}>
          <label className="field">
            <span>Tên công việc <b>*</b></span>
            <input autoFocus maxLength={180} required value={title}
              onChange={(event) => setTitle(event.target.value)}
              placeholder="VD: Hoàn thiện bài seminar" />
          </label>
          <label className="field">
            <span>Đầu ra cần đạt <b>*</b></span>
            <textarea rows={3} maxLength={450} required value={outcome}
              onChange={(event) => setOutcome(event.target.value)}
              placeholder="VD: 01 bộ slide 15 trang và bản demo chạy được" />
          </label>
          <div className="form-two">
            <label className="field"><span>Thời lượng (phút)</span>
              <input type="number" min={20} max={480} step={10} value={duration}
                onChange={(event) => setDuration(Number(event.target.value))} />
            </label>
            <label className="field"><span>Ưu tiên</span>
              <select value={priority} onChange={(event) => setPriority(Number(event.target.value))}>
                {[1, 2, 3, 4, 5].map((value) =>
                  <option key={value} value={value}>{value} — {priorityLabel[value]}</option>)}
              </select>
            </label>
          </div>
          <label className="field"><span>Hạn hoàn thành (tuỳ chọn)</span>
            <input type="date" value={deadline} onChange={(event) => setDeadline(event.target.value)} />
          </label>
          <div className="form-footer">
            <button type="button" className="btn btn-secondary" onClick={onClose}>Huỷ</button>
            <button type="submit" className="btn btn-primary" disabled={saving || !title.trim() || !outcome.trim()}>
              {saving ? <ButtonSpinner /> : <Plus size={17} />} Thêm công việc
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function SmartSteps({ plan }: { plan: Proposal }) {
  return (
    <div className="smart-list">
      {plan.steps.map((step, index) => (
        <div className="smart-step" key={index}>
          <div className="smart-step-rail">
            <span className="step-count">{index + 1}</span>
            {index !== 3 && <span className="step-line" />}
          </div>
          <div className="smart-step-body">
            <div className="smart-step-title">{step.title}</div>
            <div className="smart-step-output"><Check size={13} /> {step.deliverable}</div>
            <div className="smart-step-meta">
              <Clock3 size={12} /> {step.minutes} phút
              <span className="bullet-separator">·</span> Trước {timeVN(step.due)}
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

export default function App() {
  const [section, setSection] = useState<Section>('today')
  const [date, setDate] = useState(todayVN)
  const [goals, setGoals] = useState<Goal[]>([])
  const [calendars, setCalendars] = useState<CalendarInfo[]>([])
  const [connected, setConnected] = useState(false)
  const [aiAvailable, setAiAvailable] = useState(false)
  const [initialLoading, setInitialLoading] = useState(true)
  const [backendError, setBackendError] = useState('')
  const [toast, setToast] = useState<Toast>(null)
  const [showNewGoal, setShowNewGoal] = useState(false)
  const [savingGoal, setSavingGoal] = useState(false)
  const [targetCalendar, setTargetCalendar] = useState('')
  const [busyCalendars, setBusyCalendars] = useState<string[]>([])
  const [startHour, setStartHour] = useState(8)
  const [endHour, setEndHour] = useState(18)
  const [maxGoals, setMaxGoals] = useState(3)
  const [useAI, setUseAI] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [editDraftId, setEditDraftId] = useState<string | null>(null)
  const [savingEventId, setSavingEventId] = useState<string | null>(null)
  const [savedEvents, setSavedEvents] = useState<Record<string, string>>({})
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [eventsLoading, setEventsLoading] = useState(false)
  const [selectedEventId, setSelectedEventId] = useState('')
  const [eventOutcome, setEventOutcome] = useState('')
  const [enrichPreview, setEnrichPreview] = useState<EnrichPreview | null>(null)
  const [enrichDraft, setEnrichDraft] = useState('')
  const [previewLoading, setPreviewLoading] = useState(false)
  const [enrichSaving, setEnrichSaving] = useState(false)

  const flash = (message: string, tone: 'ok' | 'error' = 'ok') => setToast({ message, tone })
  const refreshGoals = useCallback(async () => {
    const result = await api.goals()
    setGoals(result.items)
  }, [])

  const refreshCalendars = useCallback(async () => {
    const result = await api.calendars()
    setCalendars(result.items)
    const writable = result.items.filter((item) => item.writable)
    setTargetCalendar((old) => old && writable.some((c) => c.id === old)
      ? old : writable.find((c) => c.name.toLowerCase() === 'tasks')?.id
      || writable.find((c) => c.primary)?.id || writable[0]?.id || '')
    setBusyCalendars((old) => {
      if (old.length) return old.filter((id) => result.items.some((c) => c.id === id))
      return result.items.filter((c) => c.selected && !c.name.includes('2025')
        && !/ngày lễ|holiday/i.test(c.name)).map((c) => c.id)
    })
  }, [])

  useEffect(() => {
    let alive = true
    const init = async () => {
      try {
        const [health, auth, goalResult] = await Promise.all([api.health(), api.auth(), api.goals()])
        if (!alive) return
        setAiAvailable(health.ai_available)
        setConnected(auth.connected)
        setGoals(goalResult.items)
        setBackendError('')
        if (auth.connected) {
          try { await refreshCalendars() }
          catch (error) { if (alive) setBackendError((error as Error).message) }
        }
      } catch (error) {
        if (alive) setBackendError((error as Error).message)
      } finally {
        if (alive) setInitialLoading(false)
      }
    }
    void init()
    return () => { alive = false }
  }, [refreshCalendars])

  useEffect(() => {
    setPlan(null)
    setSavedEvents({})
    setEditDraftId(null)
  }, [date, startHour, endHour, maxGoals, useAI, targetCalendar, busyCalendars])

  const readEvents = useCallback(async () => {
    if (!connected || !targetCalendar) return
    setEventsLoading(true)
    try {
      const result = await api.events(targetCalendar, date)
      setEvents(result.items)
      setSelectedEventId((old) => old && result.items.some((e) => e.id === old)
        ? old : result.items.find((e) => !e.all_day)?.id || '')
    } catch (error) {
      flash((error as Error).message, 'error')
      setEvents([])
    } finally {
      setEventsLoading(false)
    }
  }, [connected, targetCalendar, date])

  useEffect(() => {
    if (section === 'events') void readEvents()
  }, [section, readEvents])

  const selectedEvent = events.find((item) => item.id === selectedEventId) || null
  useEffect(() => {
    setEnrichPreview(null)
    setEnrichDraft('')
    if (selectedEvent) setEventOutcome('01 kết quả hoàn chỉnh có thể kiểm tra cho: ' + selectedEvent.summary)
  }, [selectedEventId, selectedEvent?.summary])

  const activeGoals = useMemo(() => goals.filter((goal) => goal.active), [goals])
  const writableCalendars = calendars.filter((item) => item.writable)
  const connectedAndWritable = connected && !!targetCalendar
  const focusMinutes = plan?.items.reduce((total, item) => total + item.goal.estimated_minutes, 0) || 0
  const targetName = calendars.find((item) => item.id === targetCalendar)?.name || 'Tasks'

  const createGoal = async (goal: GoalInput) => {
    setSavingGoal(true)
    try {
      await api.addGoal(goal)
      await refreshGoals()
      setShowNewGoal(false)
      flash('Đã thêm công việc lớn vào danh sách.')
    } catch (error) {
      flash((error as Error).message, 'error')
    } finally {
      setSavingGoal(false)
    }
  }

  const toggleGoal = async (goal: Goal) => {
    try {
      const result = await api.toggleGoal(goal.id, !goal.active)
      setGoals(result.items)
      flash(goal.active ? 'Đã tạm dừng công việc.' : 'Đã bật lại công việc.')
    } catch (error) { flash((error as Error).message, 'error') }
  }

  const deleteGoal = async (goal: Goal) => {
    if (!window.confirm('Xoá công việc "' + goal.title + '" khỏi danh sách?')) return
    try {
      await api.deleteGoal(goal.id)
      await refreshGoals()
      flash('Đã xoá công việc khỏi danh sách (không xoá sự kiện Calendar).')
    } catch (error) { flash((error as Error).message, 'error') }
  }

  const generatePlan = async () => {
    setGenerating(true)
    setPlan(null)
    try {
      const result = await api.plan({
        day: date, start_hour: startHour, end_hour: endHour,
        max_goals: maxGoals, use_ai: useAI,
        busy_calendar_ids: busyCalendars, target_calendar_id: targetCalendar || null,
      })
      setDrafts(Object.fromEntries(result.items.map((p) => [p.goal.id, p.description])))
      setSavedEvents({})
      setPlan(result)
      flash(result.items.length
        ? 'Đã tạo ' + result.items.length + ' đề xuất. Bạn có thể xem trước trước khi ghi vào lịch.'
        : 'Đã kiểm tra: không có công việc phù hợp trong khung giờ này.')
    } catch (error) { flash((error as Error).message, 'error') }
    finally { setGenerating(false) }
  }

  const saveProposal = async (proposal: Proposal) => {
    if (!targetCalendar) return
    setSavingEventId(proposal.goal.id)
    try {
      const response = await api.createEvent({
        calendar_id: targetCalendar, goal_id: proposal.goal.id,
        start: proposal.start, description: drafts[proposal.goal.id] || proposal.description,
        busy_calendar_ids: busyCalendars,
      })
      setSavedEvents((old) => ({ ...old, [proposal.goal.id]: response.url || '#' }))
      flash('Đã tạo sự kiện trong lịch ' + targetName + '.')
    } catch (error) { flash((error as Error).message, 'error') }
    finally { setSavingEventId(null) }
  }

  const previewExisting = async () => {
    if (!selectedEvent || !targetCalendar) return
    setPreviewLoading(true)
    try {
      const result = await api.previewEnrich({
        calendar_id: targetCalendar, event_id: selectedEvent.id,
        outcome: eventOutcome, use_ai: useAI,
      })
      setEnrichPreview(result)
      setEnrichDraft(result.block)
    } catch (error) { flash((error as Error).message, 'error') }
    finally { setPreviewLoading(false) }
  }

  const saveExisting = async () => {
    if (!enrichPreview || !selectedEvent) return
    setEnrichSaving(true)
    try {
      await api.applyEnrich({
        calendar_id: targetCalendar, event_id: selectedEvent.id,
        expected_description: enrichPreview.expected_description,
        block: enrichDraft,
      })
      flash('Đã cập nhật 4 TODO SMART vào description của sự kiện.')
      setEnrichPreview(null)
      await readEvents()
    } catch (error) { flash((error as Error).message, 'error') }
    finally { setEnrichSaving(false) }
  }

  const connectGoogle = () => {
    window.location.assign('http://127.0.0.1:8000/api/auth/connect')
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo"><CalendarCheck2 size={24} strokeWidth={2.1} /></div>
          <div><div className="brand-title">tool<span>calendar</span></div><div className="brand-subtitle">SMART WORKSPACE</div></div>
        </div>
        <div className="sidebar-label">KHÔNG GIAN LÀM VIỆC</div>
        <nav className="nav">
          {navigation.map(({ key, title, Icon }) => (
            <button key={key} className={'nav-item ' + (section === key ? 'active' : '')}
              onClick={() => setSection(key)}>
              <Icon size={18} strokeWidth={1.8} /><span>{title}</span>
              {section === key && <span className="nav-indicator" />}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="sidebar-tip">
            <div className="sidebar-tip-icon"><Sparkles size={17} /></div>
            <div className="sidebar-tip-title">Làm ít hơn. Tập trung hơn.</div>
            <p>Một việc lớn, bốn bước rõ ràng, kết quả có thể đo lường.</p>
          </div>
          <div className="sidebar-user"><div className="user-avatar">TC</div>
            <div><b>My Workspace</b><small>Phiên bản chạy nội bộ</small></div>
            <MoreHorizontal size={17} />
          </div>
        </div>
      </aside>

      <div className="main-shell">
        <header className="topbar">
          <div className="breadcrumbs"><span>Không gian làm việc</span><ChevronRight size={14} /><strong>
            {navigation.find((item) => item.key === section)?.title}
          </strong></div>
          <div className="topbar-actions">
            <span className={'connection-pill ' + (connected ? 'online' : '')}>
              <span className="status-dot" />
              {connected ? 'Google Calendar đã kết nối' : 'Chưa kết nối Google'}
            </span>
            <button className="topbar-icon" title="Cài đặt" onClick={() => setSection('settings')}>
              <Settings2 size={19} />
            </button>
          </div>
        </header>
        <main className="content">
          {backendError && (
            <div className="warning-banner"><CloudOff size={18} />
              <div><b>Không thể tải đầy đủ dữ liệu.</b><p>{backendError}. Kiểm tra FastAPI ở cổng 8000.</p></div>
              <button className="icon-button" onClick={() => window.location.reload()}><RefreshCw size={17} /></button>
            </div>
          )}
          {initialLoading ? (
            <div className="loading-screen"><LoaderCircle className="spin" size={28} /><p>Đang tải không gian làm việc...</p></div>
          ) : (
            <>
              {section === 'today' && (
                <>
                  <div className="page-heading">
                    <div><div className="eyebrow"><span className="eyebrow-line" /> KẾ HOẠCH THÔNG MINH</div>
                      <h1>Hôm nay, mình làm gì<span className="title-accent">?</span></h1>
                      <p>Biến mục tiêu lớn thành những bước nhỏ rõ ràng và có thể hoàn thành.</p>
                    </div>
                    <button className="btn btn-primary page-action" onClick={() => setShowNewGoal(true)}>
                      <Plus size={18} /> Thêm công việc
                    </button>
                  </div>
                  <div className="date-toolbar">
                    <div className="date-toolbar-title"><CalendarDays size={19} />
                      <span>{dayHeading(date)}</span><span className="today-tag">{date === todayVN() ? 'HÔM NAY' : 'LỊCH NGÀY'}</span>
                    </div>
                    <div className="date-toolbar-controls">
                      <button className="icon-button" aria-label="Ngày trước" onClick={() => setDate(shiftDay(date, -1))}><ChevronLeft size={19} /></button>
                      <label className="date-input-label"><input aria-label="Chọn ngày" type="date" value={date}
                        onChange={(event) => setDate(event.target.value || todayVN())} /></label>
                      <button className="icon-button" aria-label="Ngày sau" onClick={() => setDate(shiftDay(date, 1))}><ChevronRight size={19} /></button>
                      <button className="btn btn-ghost" onClick={() => setDate(todayVN())}>Về hôm nay</button>
                    </div>
                  </div>
                  <div className="stats-grid">
                    <StatCard icon={Target} number={activeGoals.length} label="Công việc đang theo dõi" hint="Mục tiêu lớn đang hoạt động" accent="violet" />
                    <StatCard icon={CalendarCheck2} number={plan?.items.length || '—'} label="Đề xuất trong ngày" hint={plan ? 'Sau khi tính lịch trống' : 'Nhấn tạo kế hoạch để xem'} accent="blue" />
                    <StatCard icon={Clock3} number={plan ? minutesLabel(focusMinutes) : '—'} label="Thời gian tập trung" hint="Tổng thời lượng công việc" accent="peach" />
                  </div>
                  <div className="dashboard-grid">
                    <section className="panel planner-panel">
                      <div className="panel-heading"><div><div className="panel-kicker">LẬP KẾ HOẠCH</div>
                        <h2>Đề xuất công việc trong ngày</h2>
                        <p>Tự tìm khung giờ trống và chia mỗi việc thành 4 bước SMART.</p>
                      </div><div className="panel-heading-icon"><Zap size={20} /></div></div>
                      <div className="planner-controls">
                        <label className="field compact"><span>Bắt đầu lúc</span>
                          <select value={startHour} onChange={(event) => setStartHour(Number(event.target.value))}>
                            {Array.from({ length: 24 }, (_, i) => <option key={i} value={i}>{String(i).padStart(2, '0')}:00</option>)}
                          </select></label>
                        <label className="field compact"><span>Kết thúc lúc</span>
                          <select value={endHour} onChange={(event) => setEndHour(Number(event.target.value))}>
                            {Array.from({ length: 24 }, (_, i) => <option key={i} value={i + 1}>{String(i + 1).padStart(2, '0')}:00</option>)}
                          </select></label>
                        <label className="field compact"><span>Số việc tối đa</span>
                          <select value={maxGoals} onChange={(event) => setMaxGoals(Number(event.target.value))}>
                            {[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n} công việc</option>)}
                          </select></label>
                      </div>
                      <div className="planner-option">
                        <div><b>{useAI ? 'AI cá nhân hoá' : 'SMART theo mẫu'}</b>
                          <span>{useAI ? 'Bốn việc nhỏ được AI tạo theo mục tiêu.' : 'Bốn bước khả thi, không tốn phí API.'}</span></div>
                        <label className="switch" title={aiAvailable ? 'Bật/tắt gợi ý AI' : 'Cần OPENAI_API_KEY để dùng AI'}>
                          <input type="checkbox" checked={useAI} disabled={!aiAvailable}
                            onChange={(event) => setUseAI(event.target.checked)} />
                          <span className="switch-track" />
                        </label>
                      </div>
                      <button className="btn btn-primary btn-wide" disabled={generating || !activeGoals.length}
                        onClick={() => void generatePlan()}>
                        {generating ? <ButtonSpinner /> : <Sparkles size={18} />}
                        {generating ? 'Đang lên kế hoạch...' : 'Tạo đề xuất cho ngày này'}
                        {!generating && <ArrowRight size={18} className="push-right" />}
                      </button>
                      {!connected && <div className="subtle-warning">
                        <CloudOff size={17} /> Chưa kết nối Google: đề xuất hiện tại chưa đối chiếu lịch bận.
                      </div>}
                    </section>
                    <section className="panel calendar-panel">
                      <div className="panel-heading"><div><div className="panel-kicker">ĐỒNG BỘ LỊCH</div>
                        <h2>Google Calendar</h2><p>Chọn lịch đích và các lịch cần tránh xung đột.</p>
                      </div><div className="panel-heading-icon blue"><CalendarDays size={20} /></div></div>
                      {connected ? (
                        <>
                          <label className="field compact"><span>Lưu công việc vào lịch</span>
                            <select value={targetCalendar} onChange={(event) => setTargetCalendar(event.target.value)}>
                              {writableCalendars.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                            </select></label>
                          <div className="calendar-source-heading">TRÁNH TRÙNG LỊCH VỚI</div>
                          <div className="calendar-source-list">
                            {calendars.map((c) => <label className="calendar-check" key={c.id}>
                              <input type="checkbox" checked={busyCalendars.includes(c.id)}
                                onChange={(event) => setBusyCalendars((old) => event.target.checked
                                  ? [...old, c.id] : old.filter((id) => id !== c.id))} />
                              <span className="calendar-color" style={{ backgroundColor: c.color }} />
                              <span>{c.name}</span>
                              {busyCalendars.includes(c.id) && <Check size={14} className="check-mark" />}
                            </label>)}
                          </div>
                        </>
                      ) : (
                        <div className="connect-card">
                          <div className="connect-art"><CalendarDays size={26} /></div>
                          <b>Kết nối Google Calendar</b>
                          <p>Xem lịch trống, tránh trùng lịch và lưu các TODO SMART.</p>
                          <button className="btn btn-outline" onClick={connectGoogle}>Kết nối ngay <ArrowUpRight size={16} /></button>
                        </div>
                      )}
                    </section>
                  </div>
                  <section className="results-section">
                    <div className="section-heading"><div><div className="panel-kicker">LỊCH TRÌNH ĐỀ XUẤT</div>
                      <h2>Việc cần hoàn thành</h2><p>Kiểm tra và chỉnh sửa trước khi tạo sự kiện trên Google.</p>
                    </div><span className="result-count">{plan ? plan.items.length + ' công việc' : 'Chưa tạo kế hoạch'}</span></div>
                    {plan?.skipped.map((reason, index) =>
                      <div className="inline-note" key={index}><Activity size={16} /> {reason}</div>)}
                    {!plan ? <EmptyState title="Một ngày tập trung bắt đầu từ đây"
                      description="Thêm mục tiêu lớn rồi nhấn “Tạo đề xuất cho ngày này” để nhận lịch SMART chi tiết."
                      action={<button className="btn btn-secondary" onClick={() => setShowNewGoal(true)}>
                        <Plus size={16} /> Thêm mục tiêu mới</button>} /> :
                      !plan.items.length ? <EmptyState title="Chưa tìm được khoảng thời gian phù hợp"
                        description="Hãy tăng khung giờ, giảm số công việc, hoặc kiểm tra các lịch đang bận." /> :
                      <div className="proposal-list">
                        {plan.items.map((proposal, index) => {
                          const done = savedEvents[proposal.goal.id] !== undefined
                          return <article className="proposal-card" key={proposal.goal.id}>
                            <div className="proposal-time">
                              <span className="time-begin">{timeVN(proposal.start)}</span>
                              <span className="time-rail" />
                              <span className="time-end">{timeVN(proposal.end)}</span>
                            </div>
                            <div className="proposal-content">
                              <div className="proposal-topline">
                                <span className="proposal-index">ƯU TIÊN {String(index + 1).padStart(2, '0')}</span>
                                <span className="proposal-duration"><Clock3 size={13} /> {minutesLabel(proposal.goal.estimated_minutes)}</span>
                              </div>
                              <h3>{proposal.goal.title}</h3>
                              <div className="proposal-outcome"><Target size={15} /> {proposal.goal.outcome}</div>
                              <div className="steps-heading"><span>04 BƯỚC THỰC HIỆN</span><span>SMART</span></div>
                              <SmartSteps plan={proposal} />
                              {editDraftId === proposal.goal.id && (
                                <label className="field draft-editor"><span>Chỉnh trực tiếp checklist trong description</span>
                                  <textarea rows={13} value={drafts[proposal.goal.id] || ''}
                                    onChange={(event) => setDrafts((old) => ({ ...old, [proposal.goal.id]: event.target.value }))} />
                                </label>
                              )}
                              <div className="proposal-actions">
                                <button className="btn btn-secondary" onClick={() => setEditDraftId(
                                  editDraftId === proposal.goal.id ? null : proposal.goal.id)}>
                                  <BookOpenText size={16} /> {editDraftId === proposal.goal.id ? 'Ẩn mô tả' : 'Sửa mô tả TODO'}
                                </button>
                                {done ? <a className="btn btn-success" href={savedEvents[proposal.goal.id] === '#' ? undefined : savedEvents[proposal.goal.id]}
                                  target="_blank" rel="noreferrer"><CheckCircle2 size={17} /> Đã lưu vào lịch <ExternalLink size={15} /></a> :
                                  <button className="btn btn-primary" disabled={!connectedAndWritable || savingEventId === proposal.goal.id}
                                    title={!connected ? 'Hãy kết nối Google Calendar trước' : undefined}
                                    onClick={() => void saveProposal(proposal)}>
                                    {savingEventId === proposal.goal.id ? <ButtonSpinner /> : <CalendarCheck2 size={17} />}
                                    Đưa vào Google Calendar
                                  </button>}
                              </div>
                            </div>
                          </article>
                        })}
                      </div>
                    }
                  </section>
                </>
              )}

              {section === 'goals' && (
                <>
                  <div className="page-heading">
                    <div><div className="eyebrow"><span className="eyebrow-line" /> MỤC TIÊU & TIẾN ĐỘ</div>
                      <h1>Công việc lớn<span className="title-accent">.</span></h1>
                      <p>Mỗi mục tiêu ở đây sẽ được chia thành 4 đầu việc có đầu ra rõ ràng.</p>
                    </div>
                    <button className="btn btn-primary page-action" onClick={() => setShowNewGoal(true)}>
                      <Plus size={18} /> Thêm công việc</button>
                  </div>
                  <div className="goals-summary"><Target size={18} /> Đang theo dõi <b>{activeGoals.length}</b> trên tổng <b>{goals.length}</b> mục tiêu.</div>
                  {goals.length ? <div className="goal-grid">
                    {[...goals].sort((a, b) => Number(b.active) - Number(a.active) || b.priority - a.priority).map((goal) =>
                      <article className={'goal-card ' + (!goal.active ? 'goal-paused' : '')} key={goal.id}>
                        <div className="goal-card-top"><span className={'priority-tag p' + goal.priority}>
                          <span className="priority-dot" /> Ưu tiên {goal.priority} · {priorityLabel[goal.priority]}
                        </span><span className="goal-state">{goal.active ? 'Đang theo dõi' : 'Đã tạm dừng'}</span></div>
                        <h3>{goal.title}</h3><p>{goal.outcome}</p>
                        <div className="goal-detail"><span><Clock3 size={14} /> {minutesLabel(goal.estimated_minutes)}</span>
                          <span><CalendarDays size={14} /> {goal.deadline || 'Không có hạn'}</span></div>
                        <div className="goal-card-footer">
                          <button className="btn btn-outline btn-small" onClick={() => void toggleGoal(goal)}>
                            {goal.active ? <Circle size={14} /> : <Check size={14} />}
                            {goal.active ? 'Tạm dừng' : 'Kích hoạt'}
                          </button>
                          <button className="icon-button delete-button" title="Xóa công việc" aria-label={'Xóa ' + goal.title}
                            onClick={() => void deleteGoal(goal)}><Trash2 size={17} /></button>
                        </div>
                      </article>)}
                  </div> : <EmptyState title="Danh sách đang trống"
                    description="Hãy tạo công việc lớn đầu tiên, kèm một đầu ra cụ thể và thời lượng dự kiến."
                    action={<button className="btn btn-primary" onClick={() => setShowNewGoal(true)}>
                      <Plus size={17} /> Tạo công việc</button>} />}
                </>
              )}

              {section === 'events' && (
                <>
                  <div className="page-heading">
                    <div><div className="eyebrow"><span className="eyebrow-line" /> NÂNG CẤP SỰ KIỆN</div>
                      <h1>SMART cho sự kiện<span className="title-accent">.</span></h1>
                      <p>Chia sự kiện đang có thành 4 TODO trong description, giữ nguyên lịch hẹn và ghi chú cũ.</p>
                    </div>
                  </div>
                  {!connectedAndWritable ?
                    <div className="event-connect"><CalendarDays size={32} />
                      <h2>Hãy kết nối Google Calendar</h2>
                      <p>Chức năng này đọc các sự kiện có sẵn rồi bổ sung checklist SMART.</p>
                      <button className="btn btn-primary" onClick={connectGoogle}>Kết nối Google <ArrowRight size={17} /></button>
                    </div> :
                    <div className="events-grid">
                      <section className="panel event-list-panel">
                        <div className="panel-heading"><div><div className="panel-kicker">CHỌN SỰ KIỆN</div>
                          <h2>Lịch hiện có</h2><p>Chọn sự kiện có giờ cụ thể để chia nhỏ.</p></div></div>
                        <div className="event-filters">
                          <label className="field compact"><span>Lịch</span>
                            <select value={targetCalendar} onChange={(event) => setTargetCalendar(event.target.value)}>
                              {writableCalendars.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                            </select></label>
                          <label className="field compact"><span>Ngày</span><input type="date" value={date}
                            onChange={(event) => setDate(event.target.value)} /></label>
                        </div>
                        {eventsLoading ? <div className="loading-compact"><ButtonSpinner /> Đang đọc sự kiện...</div> :
                          <div className="event-list">
                            {events.filter((e) => !e.all_day && e.start && e.end).map((event) =>
                              <button key={event.id} className={'event-row ' + (selectedEventId === event.id ? 'selected' : '')}
                                onClick={() => setSelectedEventId(event.id)}>
                                <div className="event-row-date"><Clock3 size={15} />
                                  {event.start ? timeVN(event.start) : '—'}</div>
                                <b>{event.summary}</b>
                                <ChevronRight size={17} />
                              </button>)}
                            {!events.some((e) => !e.all_day && e.start && e.end) &&
                              <div className="list-empty">Không có sự kiện theo giờ vào ngày này.</div>}
                          </div>}
                        <button className="btn btn-ghost btn-wide" onClick={() => void readEvents()}>
                          <RefreshCw size={15} /> Tải lại sự kiện
                        </button>
                      </section>
                      <section className="panel enrich-panel">
                        <div className="panel-heading"><div><div className="panel-kicker">PHÂN RÃ CÔNG VIỆC</div>
                          <h2>4 TODO SMART</h2><p>Mô tả được bổ sung sau khi bạn xác nhận.</p></div>
                          <div className="panel-heading-icon"><Sparkles size={19} /></div>
                        </div>
                        {selectedEvent ? <>
                          <div className="selected-event-info">
                            <span>SỰ KIỆN ĐANG CHỌN</span>
                            <b>{selectedEvent.summary}</b>
                            {selectedEvent.start && selectedEvent.end &&
                              <small><Clock3 size={14} /> {timeVN(selectedEvent.start)}–{timeVN(selectedEvent.end)} · {dayHeading(date)}</small>}
                          </div>
                          <label className="field"><span>Đầu ra cần đạt</span>
                            <textarea rows={3} value={eventOutcome}
                              onChange={(event) => setEventOutcome(event.target.value)} maxLength={450} />
                          </label>
                          <button className="btn btn-primary btn-wide" disabled={previewLoading || !eventOutcome.trim()}
                            onClick={() => void previewExisting()}>
                            {previewLoading ? <ButtonSpinner /> : <Sparkles size={17} />}
                            {previewLoading ? 'Đang chuẩn bị...' : 'Xem trước 4 bước SMART'}
                          </button>
                          {enrichPreview && <div className="enrich-review">
                            <div className="review-heading"><CheckCheck size={17} /> KIỂM TRA TRƯỚC KHI LƯU</div>
                            <label className="field"><span>Checklist sẽ bổ sung vào description</span>
                              <textarea className="description-editor" rows={17} value={enrichDraft}
                                onChange={(event) => setEnrichDraft(event.target.value)} />
                            </label>
                            <p className="review-note"><ShieldCheck size={14} /> Không sửa thời gian, tiêu đề và ghi chú khác của sự kiện.</p>
                            <button className="btn btn-primary btn-wide" disabled={enrichSaving}
                              onClick={() => void saveExisting()}>
                              {enrichSaving ? <ButtonSpinner /> : <CheckCircle2 size={17} />}
                              Xác nhận cập nhật description
                            </button>
                          </div>}
                        </> : <EmptyState title="Chọn một sự kiện bên trái"
                          description="Sau khi chọn, bạn có thể đề xuất 4 TODO và chỉnh nội dung trước khi lưu." />}
                      </section>
                    </div>}
                </>
              )}

              {section === 'settings' && (
                <>
                  <div className="page-heading"><div>
                    <div className="eyebrow"><span className="eyebrow-line" /> THIẾT LẬP HỆ THỐNG</div>
                    <h1>Kết nối & cài đặt<span className="title-accent">.</span></h1>
                    <p>Quản lý kết nối Google và cách hệ thống chuẩn bị kế hoạch.</p>
                  </div></div>
                  <div className="settings-grid">
                    <section className="panel settings-panel">
                      <div className="settings-title"><div className="settings-icon"><CalendarDays size={22} /></div>
                        <div><h2>Google Calendar</h2><p>Đọc lịch bận và lưu công việc vào lịch bạn chọn.</p></div></div>
                      <div className="settings-status"><span className={'status-dot ' + (connected ? 'green' : '')} />
                        {connected ? 'Đã kết nối và sẵn sàng' : 'Chưa kết nối'}
                      </div>
                      {!connected && <button className="btn btn-primary" onClick={connectGoogle}>
                        Kết nối tài khoản Google <ArrowUpRight size={16} /></button>}
                      {connected && <>
                        <div className="calendar-settings-list">{calendars.map((calendar) =>
                          <div className="calendar-settings-row" key={calendar.id}>
                            <span className="calendar-color" style={{ backgroundColor: calendar.color }} />
                            <div><b>{calendar.name}</b><small>{calendar.writable ? 'Có quyền ghi' : 'Chỉ đọc'}
                              {calendar.primary ? ' · Lịch chính' : ''}</small></div>
                            <CheckCircle2 size={17} className="green-ink" />
                          </div>)}</div>
                        <button className="btn btn-outline" onClick={() => void refreshCalendars()
                          .then(() => flash('Đã làm mới danh sách lịch.'))
                          .catch((error) => flash((error as Error).message, 'error'))}>
                          <RefreshCw size={15} /> Làm mới danh sách lịch
                        </button>
                      </>}
                    </section>
                    <section className="panel settings-panel">
                      <div className="settings-title"><div className="settings-icon purple"><ShieldCheck size={22} /></div>
                        <div><h2>Dữ liệu và quyền riêng tư</h2>
                          <p>Thiết kế ưu tiên chạy trên máy cá nhân.</p></div></div>
                      <div className="settings-detail"><CheckCircle2 size={17} />
                        <span>Token Google OAuth được lưu ở máy chạy backend, không đưa lên GitHub.</span></div>
                      <div className="settings-detail"><CheckCircle2 size={17} />
                        <span>Chỉ ghi sự kiện khi bạn bấm xác nhận.</span></div>
                      <div className="settings-detail"><CheckCircle2 size={17} />
                        <span>4 TODO là checklist văn bản trong description, không phải Google Tasks.</span></div>
                      <div className="settings-detail"><CheckCircle2 size={17} />
                        <span>AI {aiAvailable ? 'đã được cấu hình và có thể bật theo nhu cầu.' : 'chưa bật; chế độ SMART mẫu vẫn hoạt động.'}</span></div>
                      <div className="settings-footnote"><ShieldCheck size={16} />
                        Không mở cổng FastAPI ra Internet khi chưa có xác thực người dùng.</div>
                    </section>
                  </div>
                </>
              )}
            </>
          )}
        </main>
        <footer className="footer">
          <span>© Tool Calendar · Lập kế hoạch với phương pháp SMART</span>
          <span><ShieldCheck size={14} /> Local-first · Asia/Ho_Chi_Minh</span>
        </footer>
      </div>
      {showNewGoal && <NewGoalModal onClose={() => setShowNewGoal(false)}
        onSave={createGoal} saving={savingGoal} />}
      {toast && <div className={'toast ' + toast.tone} role="status">
        {toast.tone === 'ok' ? <CheckCircle2 size={19} /> : <Activity size={19} />}
        <span>{toast.message}</span>
        <button className="toast-close" onClick={() => setToast(null)} aria-label="Đóng thông báo"><X size={16} /></button>
      </div>}
    </div>
  )
}
