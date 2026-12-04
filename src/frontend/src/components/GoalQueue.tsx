import { PauseCircle, PlayCircle, Plus, Trash2 } from 'lucide-react'
import type { Goal } from '../api'

export function GoalQueue({ goals, add, toggle, remove }: {
  goals: Goal[]; add: () => void
  toggle: (goal: Goal) => void; remove: (goal: Goal) => void
}) {
  return <section className="goal-queue">
    <div className="goal-queue-head">
      <div><strong>Công việc nguồn</strong><p>Danh sách cục bộ để đề xuất lịch mới; lịch thật vẫn ở Google Calendar.</p></div>
      <button className="btn light" onClick={add}><Plus size={15} /> Thêm công việc</button>
    </div>
    {!goals.length ? <p className="queue-empty">Chưa có công việc. Bấm “Thêm công việc” để bắt đầu.</p> :
      <div className="queue-items">{goals.map((goal) => <div className="queue-item" key={goal.id}>
        <div><b>{goal.title}</b><span>{goal.estimated_minutes} phút · Ưu tiên {goal.priority}
          {!goal.active ? ' · Tạm dừng' : ''}</span></div>
        <button className="icon-close" title={goal.active ? 'Tạm dừng' : 'Kích hoạt'}
          aria-label={(goal.active ? 'Tạm dừng ' : 'Kích hoạt ') + goal.title}
          onClick={() => toggle(goal)}>{goal.active ? <PauseCircle size={16} /> : <PlayCircle size={16} />}</button>
        <button className="icon-close" title="Xóa công việc" aria-label={'Xóa ' + goal.title}
          onClick={() => remove(goal)}><Trash2 size={16} /></button>
      </div>)}</div>}
  </section>
}
