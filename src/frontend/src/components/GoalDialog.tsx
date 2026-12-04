import { useState, type FormEvent } from 'react'
import { Plus, X } from 'lucide-react'
import type { GoalInput } from '../api'

export function GoalDialog({ close, save }: {
  close: () => void; save: (data: GoalInput) => Promise<boolean>
}) {
  const [title, setTitle] = useState('')
  const [outcome, setOutcome] = useState('')
  const [minutes, setMinutes] = useState(120)
  const [priority, setPriority] = useState(3)
  const [deadline, setDeadline] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setBusy(true)
    const ok = await save({
      title: title.trim(), outcome: outcome.trim(),
      estimated_minutes: minutes, priority, deadline: deadline || null,
    })
    setBusy(false)
    if (ok) close()
  }
  return <div className="overlay" onMouseDown={(e) => {
    if (e.target === e.currentTarget) close()
  }}><div className="dialog" role="dialog" aria-modal="true" aria-labelledby="goal-title">
      <button className="icon-close" aria-label="Đóng" onClick={close}><X size={19} /></button>
      <span className="eyebrow">TẠO MỤC TIÊU</span>
      <h2 id="goal-title">Thêm công việc lớn</h2>
      <p>Mỗi mục tiêu sẽ được chia thành đúng 4 bước SMART.</p>
      <form onSubmit={(e) => void submit(e)}>
        <label>Tên công việc <input required maxLength={180} value={title}
          onChange={(e) => setTitle(e.target.value)} placeholder="Ví dụ: Chuẩn bị seminar" /></label>
        <label>Đầu ra có thể kiểm chứng <textarea required maxLength={450} rows={3}
          value={outcome} onChange={(e) => setOutcome(e.target.value)}
          placeholder="Ví dụ: Bộ slide 15 trang và một demo" /></label>
        <div className="form-grid"><label>Thời lượng (phút)
          <input type="number" min={20} max={480} step={10} value={minutes}
            onChange={(e) => setMinutes(Number(e.target.value))} /></label>
          <label>Ưu tiên (1–5)<select value={priority}
            onChange={(e) => setPriority(Number(e.target.value))}>
            {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
          </select></label></div>
        <label>Hạn chót (tuỳ chọn) <input type="date" value={deadline}
          onChange={(e) => setDeadline(e.target.value)} /></label>
        <div className="dialog-actions"><button type="button" className="btn light" onClick={close}>Huỷ</button>
          <button type="submit" className="btn primary" disabled={busy || !title.trim() || !outcome.trim()}>
            <Plus size={17} /> {busy ? 'Đang lưu…' : 'Lưu công việc'}
          </button></div>
      </form>
    </div></div>
}
