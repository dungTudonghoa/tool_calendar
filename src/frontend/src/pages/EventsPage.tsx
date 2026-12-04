import { CalendarDays, BookOpen, CheckCircle2, Clock3, Copy, ExternalLink, RefreshCw, Sparkles } from 'lucide-react'
import { type CalendarEvent, type CalendarInfo, type EnrichPreview } from '../api'
import { dayHeading, timeVN } from '../date'
import { copyCalendarText } from '../clipboard'
import { Empty } from '../components/Heading'
import { useCalendarEvents, useEnrichEvent } from '../hooks/useCalendarEvents'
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

function EventReview({ draft, source, change, apply, remember, saving, notify }: {
  draft: string; source?: string; change: (value: string) => void; apply: () => void; remember: () => void
  saving: boolean; notify: Notify
}) {
  const copy = async () => {
    try {
      await copyCalendarText(draft)
      notify('Đã sao chép! Mở sự kiện Google Calendar và dán vào phần mô tả.')
    } catch (error) { notify((error as Error).message, 'error') }
  }
  return <div className="event-review">
    <h3><CheckCircle2 size={17} /> Chỉnh sửa và sao chép</h3>
    {source && <p>Gợi ý từ: {source}. Hãy chỉnh 4 Todo theo công việc thực tế.</p>}
    <label className="field-label">Kết quả và 4 việc cần làm (Kq / Todo)
      <textarea rows={8} value={draft} onChange={(e) => change(e.target.value)} /></label>
    <p>Chọn sao chép để tự dán vào Calendar; hoặc cho phép ghi trực tiếp.
      Khi ghi trực tiếp, giờ và ghi chú cá nhân khác được giữ nguyên.</p>
    <div className="copy-actions">
      <button className="btn light" onClick={() => void copy()}>
        <Copy size={16} /> Sao chép nội dung</button>
      <button className="btn light" disabled={saving} onClick={remember}>
        <BookOpen size={16} /> Ghi nhớ mẫu</button>
      <button className="btn primary" disabled={saving} onClick={apply}>
        <CheckCircle2 size={16} /> {saving ? 'Đang ghi…' : 'Ghi trực tiếp vào Calendar'}</button>
    </div>
  </div>
}

function ExistingEventEditor({ event, day, enrichment, notify }: {
  event: CalendarEvent | undefined; day: string
  enrichment: ReturnType<typeof useEnrichEvent>; notify: Notify
}) {
  if (!event) return <Empty title="Chọn sự kiện ở bên trái"
    description="Bạn sẽ xem trước checklist và có thể chỉnh sửa trước khi ghi." />
  return <>
    <div className="event-selected"><small>SỰ KIỆN ĐÃ CHỌN</small>
      <strong>{event.summary}</strong><span>{dayHeading(day)}</span>
      {event.url && <a className="event-open" href={event.url} target="_blank" rel="noopener noreferrer">
        Mở trong Google Calendar <ExternalLink size={13} /></a>}</div>
    <label className="field-label">Đầu ra cần đạt
      <textarea rows={3} maxLength={450} value={enrichment.outcome}
        onChange={(e) => enrichment.setOutcome(e.target.value)} /></label>
    <button className="btn primary full" disabled={enrichment.busy || !enrichment.outcome.trim()}
      onClick={() => void enrichment.prepare()}><Sparkles size={16} /> Xem trước 4 bước SMART</button>
    {enrichment.preview && <EventReview draft={enrichment.draft}
      source={enrichment.preview.suggestion_source} notify={notify}
      change={enrichment.setDraft} saving={enrichment.busy}
      apply={() => void enrichment.apply()}
      remember={() => void enrichment.remember()} />}
  </>
}

export function EventsPage({ calendars, connected, calendarId, setCalendarId,
  day, setDay, useAI, notify }: Props) {
  const source = useCalendarEvents(calendarId, day, connected, notify)
  const selectedEvent = source.events.find((event) => event.id === source.selected)
  const enrichment = useEnrichEvent(calendarId, selectedEvent, useAI, notify, source.refresh)
  return <>
    <div className="section-intro"><span className="eyebrow">ĐỀ XUẤT CHO LỊCH CÓ SẴN</span>
      <h2>Chọn sự kiện và tạo 4 bước SMART</h2><p>Chỉ cập nhật phần mô tả sự kiện khi bạn xác nhận.</p></div>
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
              {calendars.filter((c) => c.writable).map((c) =>
                <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
            <label>Ngày<input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
          </div>
          <EventPicker events={source.events} selected={source.selected}
            select={source.setSelected} loading={source.loading} />
          <button className="btn light full" onClick={() => void source.refresh()}>
            <RefreshCw size={16} /> Tải lại sự kiện</button>
        </section>
        <section className="panel"><div className="panel-intro">
          <span className="eyebrow">PHÂN RÃ CÔNG VIỆC</span><h2>Kq và 4 Todo</h2>
          <p>Chỉ cập nhật description sau khi xác nhận.</p></div>
          <ExistingEventEditor event={selectedEvent} day={day} enrichment={enrichment} notify={notify} />
        </section>
      </div>}
  </>
}
