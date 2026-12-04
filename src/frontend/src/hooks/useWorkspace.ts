import { useCallback, useEffect, useState, type Dispatch, type SetStateAction } from 'react'
import { api, type CalendarInfo, type Goal, type GoalInput } from '../api'

export type Notice = { message: string; kind: 'success' | 'error' }
type Notify = (message: string, kind?: Notice['kind']) => void

function useGoalActions(setGoals: Dispatch<SetStateAction<Goal[]>>,
  refreshGoals: () => Promise<void>, notify: Notify) {
  const addGoal = async (input: GoalInput) => {
    try {
      await api.addGoal(input)
      await refreshGoals()
      notify('Đã lưu công việc lớn.')
      return true
    } catch (error) { notify((error as Error).message, 'error'); return false }
  }
  const toggleGoal = async (goal: Goal) => {
    try {
      setGoals((await api.toggleGoal(goal.id, !goal.active)).items)
      notify(goal.active ? 'Đã tạm dừng công việc.' : 'Đã kích hoạt công việc.')
    } catch (error) { notify((error as Error).message, 'error') }
  }
  const removeGoal = async (goal: Goal) => {
    if (!window.confirm('Xóa công việc "' + goal.title + '" khỏi danh sách?')) return
    try {
      await api.deleteGoal(goal.id)
      await refreshGoals()
      notify('Đã xóa công việc khỏi danh sách, không xóa sự kiện Calendar.')
    } catch (error) { notify((error as Error).message, 'error') }
  }
  return { addGoal, toggleGoal, removeGoal }
}

export function useWorkspace() {
  const [goals, setGoals] = useState<Goal[]>([])
  const [calendars, setCalendars] = useState<CalendarInfo[]>([])
  const [connected, setConnected] = useState(false)
  const [aiAvailable, setAiAvailable] = useState(false)
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState<Notice | null>(null)
  const notify = useCallback<Notify>((message, kind = 'success') =>
    setNotice({ message, kind }), [])
  const refreshGoals = useCallback(async () => setGoals((await api.goals()).items), [])
  const refreshCalendars = useCallback(async () =>
    setCalendars((await api.calendars()).items), [])

  useEffect(() => {
    let mounted = true
    async function bootstrap() {
      try {
        const [health, auth, goalList] = await Promise.all([
          api.health(), api.auth(), api.goals(),
        ])
        if (!mounted) return
        setAiAvailable(health.ai_available)
        setConnected(auth.connected)
        setGoals(goalList.items)
        if (auth.connected) await refreshCalendars()
      } catch (error) {
        if (mounted) notify((error as Error).message, 'error')
      } finally {
        if (mounted) setLoading(false)
      }
    }
    void bootstrap()
    return () => { mounted = false }
  }, [notify, refreshCalendars])

  const actions = useGoalActions(setGoals, refreshGoals, notify)
  return {
    goals, calendars, connected, aiAvailable, loading, notice, setNotice,
    notify, refreshCalendars, ...actions,
  }
}
