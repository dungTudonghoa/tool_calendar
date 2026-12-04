import { useEffect, useState } from 'react'
import type { PlanInput } from './api'
import { todayVN } from './date'
import { Layout, type Page } from './components/Layout'
import { GoalDialog } from './components/GoalDialog'
import { useWorkspace } from './hooks/useWorkspace'
import { TodayPage } from './pages/TodayPage'
import { GoalsPage } from './pages/GoalsPage'
import { EventsPage } from './pages/EventsPage'
import { SettingsPage } from './pages/SettingsPage'

export default function App() {
  const workspace = useWorkspace()
  const [page, setPage] = useState<Page>('today')
  const [showDialog, setShowDialog] = useState(false)
  const [input, setInput] = useState<PlanInput>({
    day: todayVN(), start_hour: 8, end_hour: 18, max_goals: 3,
    use_ai: false, target_calendar_id: null, busy_calendar_ids: [],
  })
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

  return <Layout page={page} onPage={setPage} connected={workspace.connected}
    notice={workspace.notice} dismiss={() => workspace.setNotice(null)}>
    {workspace.loading ? <p className="loading-state">Đang tải không gian làm việc…</p> :
      page === 'today' ? <TodayPage goals={workspace.goals} calendars={workspace.calendars}
        connected={workspace.connected} aiAvailable={workspace.aiAvailable}
        input={input} change={setInput} notify={workspace.notify}
        addGoal={() => setShowDialog(true)} /> :
      page === 'goals' ? <GoalsPage goals={workspace.goals} add={() => setShowDialog(true)}
        toggle={(g) => void workspace.toggleGoal(g)} remove={(g) => void workspace.removeGoal(g)} /> :
      page === 'events' ? <EventsPage calendars={workspace.calendars}
        connected={workspace.connected} calendarId={input.target_calendar_id || ''}
        setCalendarId={(id) => setInput((old) => ({ ...old, target_calendar_id: id }))}
        day={input.day} setDay={(day) => setInput((old) => ({ ...old, day }))}
        useAI={input.use_ai} notify={workspace.notify} /> :
      <SettingsPage connected={workspace.connected} calendars={workspace.calendars}
        aiAvailable={workspace.aiAvailable}
        refresh={() => void workspace.refreshCalendars().catch((e) =>
          workspace.notify((e as Error).message, 'error'))} />}
    {showDialog && <GoalDialog close={() => setShowDialog(false)} save={workspace.addGoal} />}
  </Layout>
}
