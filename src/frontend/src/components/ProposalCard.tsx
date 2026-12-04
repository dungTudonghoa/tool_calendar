import { useState } from 'react'
import { BookOpen, CalendarPlus2, CheckCircle2, Clock3, Copy, PencilLine, Target } from 'lucide-react'
import type { Proposal } from '../api'
import { minutesLabel, timeVN } from '../date'

function Steps({ proposal }: { proposal: Proposal }) {
  return <div className="steps">
    {proposal.steps.map((step, index) => <div className="step" key={index}>
      <span className="step-index">{index + 1}</span>
      <div><b>{step.title}</b></div>
    </div>)}
  </div>
}
export function ProposalCard({ proposal, value, setValue, onSave, onCopy, onRemember, saving, saved, connected }: {
  proposal: Proposal; value: string; setValue: (value: string) => void
  onSave: () => void; onCopy: () => void; onRemember: () => void
  saving: boolean; saved: string | undefined; connected: boolean
}) {
  const [editing, setEditing] = useState(false)
  return <article className="proposal-row">
    <div className="time-axis"><b>{timeVN(proposal.start)}</b><span />
      <small>{timeVN(proposal.end)}</small></div>
    <div className="proposal-card">
      <div className="proposal-head"><span className="eyebrow">{proposal.suggestion_source || 'KẾ HOẠCH THEO MẪU'}</span>
        <span className="duration"><Clock3 size={14} /> {minutesLabel(proposal.goal.estimated_minutes)}</span></div>
      <h3>{proposal.goal.title}</h3>
      <p className="outcome"><Target size={16} /> {proposal.goal.outcome}</p>
      <div className="steps-title">04 VIỆC CẦN LÀM</div>
      <Steps proposal={proposal} />
      {editing && <label className="draft-field">Chỉnh nội dung description
        <textarea rows={8} value={value} onChange={(e) => setValue(e.target.value)} /></label>}
      <div className="proposal-actions">
        <button className="btn light" onClick={onCopy}><Copy size={16} /> Sao chép TODO</button>
        <button className="btn light" onClick={onRemember}><BookOpen size={16} /> Ghi nhớ mẫu</button>
        <button className="btn light" onClick={() => setEditing(!editing)}>
          <PencilLine size={16} /> {editing ? 'Ẩn mô tả' : 'Sửa TODO'}</button>
        {saved !== undefined
          ? <a className="btn completed" href={saved || undefined}
              target="_blank" rel="noreferrer"><CheckCircle2 size={16} /> Đã lưu vào lịch</a>
          : <button className="btn primary" disabled={!connected || saving} onClick={onSave}>
              <CalendarPlus2 size={16} /> {saving ? 'Đang lưu…' : 'Ghi vào Google Calendar'}</button>}
      </div>
    </div>
  </article>
}
