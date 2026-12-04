import { Clock3, PauseCircle, PlayCircle, Plus, Trash2 } from 'lucide-react'
import type { Goal } from '../api'
import { minutesLabel } from '../date'
import { Empty, Heading } from '../components/Heading'

function GoalTile({ goal, toggle, remove }: {
  goal: Goal; toggle: (g: Goal) => void; remove: (g: Goal) => void
}) {
  return <article className={'goal-tile' + (goal.active ? '' : ' paused')}>
    <div className="goal-tile-head"><span className="priority-pill">Ưu tiên {goal.priority}</span>
      <span>{goal.active ? 'Đang theo dõi' : 'Tạm dừng'}</span></div>
    <h3>{goal.title}</h3><p>{goal.outcome}</p>
    <div className="goal-meta"><span><Clock3 size={14} /> {minutesLabel(goal.estimated_minutes)}</span>
      <span>{goal.deadline || 'Không có hạn'}</span></div>
    <div className="goal-actions">
      <button className="btn light" onClick={() => toggle(goal)}>
        {goal.active ? <PauseCircle size={16} /> : <PlayCircle size={16} />}
        {goal.active ? 'Tạm dừng' : 'Kích hoạt'}</button>
      <button className="icon-close" title="Xóa mục tiêu" aria-label={'Xoá ' + goal.title}
        onClick={() => remove(goal)}><Trash2 size={17} /></button>
    </div>
  </article>
}
export function GoalsPage({ goals, add, toggle, remove }: {
  goals: Goal[]; add: () => void; toggle: (goal: Goal) => void; remove: (goal: Goal) => void
}) {
  return <>
    <Heading eyebrow="Mục tiêu & tiến độ" title="Công việc lớn"
      description="Mỗi mục tiêu được chia thành bốn đầu việc có đầu ra rõ ràng."
      action={<button className="btn primary" onClick={add}><Plus size={17} /> Thêm công việc</button>} />
    <div className="goals-summary">{goals.filter((g) => g.active).length} / {goals.length} mục tiêu đang hoạt động</div>
    {goals.length ? <div className="goal-grid">{[...goals]
      .sort((a, b) => Number(b.active) - Number(a.active) || b.priority - a.priority)
      .map((goal) => <GoalTile key={goal.id} goal={goal} toggle={toggle} remove={remove} />)}</div> :
      <Empty title="Chưa có công việc nào"
        description="Thêm việc lớn đầu tiên cùng đầu ra, thời lượng và ưu tiên."
        action={<button className="btn primary" onClick={add}><Plus size={17} /> Tạo công việc</button>} />}
  </>
}
