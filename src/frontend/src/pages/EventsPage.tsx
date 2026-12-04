import { useCallback, useEffect, useState } from 'react'
import { CalendarDays, CheckCircle2, Clock3, RefreshCw, Sparkles } from 'lucide-react'
import { api, type CalendarEvent, type CalendarInfo, type EnrichPreview } from '../api'
import { dayHeading, timeVN } from '../date'
import { Empty, Heading } from '../components/Heading'
import type { Notice } from '../hooks/useWorkspace'

type Notify = (message: string, kind?: Notice['kind']) => void
type Props = {
  calendars: CalendarInfo[]; connected: boolean; calendarId: string
  setCalendarId: (id: string) => void; day: string; setDay: (date: string) => void
  useAI: boolean; notify: Notify
}

function EventPicker({ events, selected, select, loading }: {
  events: CalendarEvent[]; selected: string; select: (id: string) => void; loading: boolean
}) {
  const timed = events.filter((item) => !item.all_day && item.start && item.end)
  return <div className="event-list">
    {loading ? <p>Đang đọc sự kiện…</p> : timed.length
      ? timed.map((event) => <button key={event.id}
          className={'event-item' + (event.id === selected ? ' selected' : '')}
          onClick={() => select(event.id)}><small><Clock3 size={13} />
            {event.start ? timeVN(event.start) : '—'}</small>
          <strong>{event.summary}</strong></button>)
      : <p>Không có sự kiện có giờ cụ thể trong ngày này.</p>}
  </div>
}
function EventReview({ preview, draft, change, apply, saving }: {
  preview: EnrichPreview; draft: string; change: (value: string) => void
  apply: () => void; saving: boolean
}) {
  return <div className="event-review">
    <h3><CheckCircle2 size={17} /> Kiểm tra trước khi ghi</h3>
    <label className="field-label">4 TODO trong description
      <textarea rows={18} value={draft} onChange={(e) => change(e.target.value)} /></label>
    <p>Ghi chú bên ngoài khối SMART và thời gian của sự kiện được giữ nguyên.</p>
    <button className="btn primary full" disabled={saving} onClick={apply}>
      <CheckCircle2 size={16} /> {saving ? 'Đang cập nhật…' : 'Xác nhận cập nhật description'}</button>
  </div>
}
export function EventsPage({ calendars, connected, calendarId, setCalendarId,
  day, setDay, useAI, notify }: Props) {
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [selected, setSelected] = useState('')
  const [outcome, setOutcome] = useState('')
  const [preview, setPreview] = useState<EnrichPreview | null>(null)
  const [draft, setDraft] = useState('')
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const writable = calendars.filter((item) => item.writable)

  const refresh = useCallback(async () => {
    if (!connected || !calendarId) return
    setLoading(true)
    try {
      const result = await api.events(calendarId, day)
      setEvents(result.items)
      setSelected((old) => result.items.some((event) => event.id === old)
        ? old : result.items.find((event) => !event.all_day)?.id || '')
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setLoading(false) }
  }, [connected, calendarId, day, notify])
  useEffect(() => { void refresh() }, [refresh])
  useEffect(() => {
    setPreview(null)
    const event = events.find((item) => item.id === selected)
    setOutcome(event ? '01 kết quả có thể kiểm chứng cho: ' + event.summary : '')
  }, [selected, events])
  const selectedEvent = events.find((item) => item.id === selected)

  const prepare = async () => {
    setLoading(true)
    try {
      const result = await api.previewEnrich({
        calendar_id: calendarId, event_id: selected,
        outcome, use_ai: useAI,
      })
      setPreview(result)
      setDraft(result.block)
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setLoading(false) }
  }
  const apply = async () => {
    if (!preview) return
    setSaving(true)
    try {
      await api.applyEnrich({
        calendar_id: calendarId, event_id: selected,
        expected_description: preview.expected_description, block: draft,
      })
      notify('Đã cập nhật 4 TODO SMART trên Google Calendar.')
      setPreview(null)
      await refresh()
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setSaving(false) }
  }
  return <>
    <Heading eyebrow="Nâng cấp sự kiện" title="SMART cho sự kiện"
      description="Chia sự kiện có sẵn thành 4 TODO, giữ nguyên lịch hẹn và ghi chú khác." />
    {!connected || !calendarId ? <Empty title="Kết nối Google Calendar"
      description="Đăng nhập Google để đọc sự kiện và bổ sung checklist SMART."
      action={<button className="btn primary" onClick={() =>
        window.location.assign('http://127.0.0.1:8000/api/auth/connect')}>
        <CalendarDays size={17} /> Kết nối Google</button>} /> :
      <div className="dashboard-grid">
        <section className="panel"><div className="panel-intro">
          <span className="eyebrow">CHỌN SỰ KIỆN</span><h2>Lịch hiện có</h2>
          <p>Chọn lịch và sự kiện có giờ cụ thể.</p></div>
          <div className="control-grid two">
            <label>Lịch<select value={calendarId} onChange={(e) => setCalendarId(e.target.value)}>
              {writable.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select></label>
            <label>Ngày<input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
          </div>
          <EventPicker events={events} selected={selected} select={setSelected} loading={loading} />
          <button className="btn light full" onClick={() => void refresh()}>
            <RefreshCw size={16} /> Tải lại sự kiện</button>
        </section>
        <section className="panel"><div className="panel-intro">
          <span className="eyebrow">PHÂN RÃ CÔNG VIỆC</span><h2>Bốn TODO SMART</h2>
          <p>Chỉ cập nhật description sau khi xác nhận.</p></div>
          {selectedEvent ? <><div className="event-selected"><small>SỰ KIỆN ĐÃ CHỌN</small>
            <strong>{selectedEvent.summary}</strong><span>{dayHeading(day)}</span></div>
            <label className="field-label">Đầu ra cần đạt
              <textarea rows={3} maxLength={450} value={outcome}
                onChange={(e) => setOutcome(e.target.value)} /></label>
            <button className="btn primary full" disabled={loading || !outcome.trim()}
              onClick={() => void prepare()}><Sparkles size={16} /> Xem trước 4 bước SMART</button>
            {preview && <EventReview preview={preview} draft={draft}
              change={setDraft} saving={saving} apply={() => void apply()} />}
          </> : <Empty title="Chọn sự kiện ở bên trái"
            description="Bạn sẽ xem trước checklist và có thể chỉnh sửa trước khi ghi." />}
        </section>
      </div>}
  </>
}
