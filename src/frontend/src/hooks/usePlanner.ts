import { useEffect, useState } from 'react'
import { api, type PlanInput, type PlanResponse, type Proposal } from '../api'
import type { Notice } from './useWorkspace'

type Notify = (message: string, kind?: Notice['kind']) => void
export function usePlanner(input: PlanInput, notify: Notify) {
  const [plan, setPlan] = useState<PlanResponse | null>(null)
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [saved, setSaved] = useState<Record<string, string>>({})
  const [generating, setGenerating] = useState(false)
  const [savingId, setSavingId] = useState<string | null>(null)

  useEffect(() => {
    // Old suggestions must not be committed after date or availability settings change.
    setPlan(null)
    setSaved({})
  }, [
    input.day, input.start_hour, input.end_hour, input.max_goals,
    input.target_calendar_id, input.use_ai, input.busy_calendar_ids.join('|'),
  ])

  const generate = async () => {
    setGenerating(true)
    try {
      const result = await api.plan(input)
      setPlan(result)
      setSaved({})
      setDrafts(Object.fromEntries(result.items.map((item) =>
        [item.goal.id, item.description])))
      notify('Đã tạo ' + result.items.length + ' đề xuất SMART.')
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setGenerating(false) }
  }

  const save = async (proposal: Proposal) => {
    if (!input.target_calendar_id) return
    setSavingId(proposal.goal.id)
    try {
      const event = await api.createEvent({
        calendar_id: input.target_calendar_id,
        goal_id: proposal.goal.id,
        start: proposal.start,
        description: drafts[proposal.goal.id] ?? proposal.description,
        busy_calendar_ids: input.busy_calendar_ids,
      })
      setSaved((old) => ({ ...old, [proposal.goal.id]: event.url ?? '' }))
      notify('Google Calendar đã xác nhận tạo sự kiện.')
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setSavingId(null) }
  }

  return { plan, drafts, setDrafts, saved, generating, savingId, generate, save }
}
