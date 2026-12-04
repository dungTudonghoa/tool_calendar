import { useCallback, useEffect, useState } from 'react'
import { api, type CalendarEvent, type EnrichPreview } from '../api'
import type { Notice } from './useWorkspace'

type Notify = (message: string, kind?: Notice['kind']) => void

export function useCalendarEvents(calendarId: string, day: string,
  connected: boolean, notify: Notify) {
  const [events, setEvents] = useState<CalendarEvent[]>([])
  const [selected, setSelected] = useState('')
  const [loading, setLoading] = useState(false)
  const refresh = useCallback(async () => {
    if (!connected || !calendarId) return
    setLoading(true)
    try {
      const response = await api.events(calendarId, day)
      setEvents(response.items)
      setSelected((previous) => response.items.some((event) => event.id === previous)
        ? previous : response.items.find((event) => !event.all_day)?.id || '')
    } catch (error) {
      notify((error as Error).message, 'error')
    } finally { setLoading(false) }
  }, [connected, calendarId, day, notify])
  useEffect(() => { void refresh() }, [refresh])
  return { events, selected, setSelected, loading, refresh }
}

export function useEnrichEvent(calendarId: string, event: CalendarEvent | undefined,
  useAI: boolean, notify: Notify, refresh: () => Promise<void>) {
  const [outcome, setOutcome] = useState('')
  const [preview, setPreview] = useState<EnrichPreview | null>(null)
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    setOutcome(event?.summary || '')
    setPreview(null)
  }, [event?.id, event?.summary])

  const prepare = async () => {
    if (!event || !outcome.trim()) return
    setBusy(true)
    try {
      const response = await api.previewEnrich({
        calendar_id: calendarId, event_id: event.id, outcome, use_ai: useAI,
      })
      setPreview(response)
      setDraft(response.block)
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setBusy(false) }
  }
  const remember = async () => {
    if (!event || !preview) return
    setBusy(true)
    try {
      await api.rememberTodo({ title: event.summary, description: draft })
      notify('Đã ghi nhớ mẫu 4 Todo trên máy này; không thay đổi Google Calendar.')
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setBusy(false) }
  }
  const apply = async () => {
    if (!event || !preview) return
    setBusy(true)
    try {
      await api.applyEnrich({
        calendar_id: calendarId, event_id: event.id,
        expected_description: preview.expected_description, block: draft,
      })
      setPreview(null)
      notify('Đã cập nhật Kq và 4 Todo trên Google Calendar.')
      await refresh()
    } catch (error) { notify((error as Error).message, 'error') }
    finally { setBusy(false) }
  }
  return { outcome, setOutcome, preview, draft, setDraft, busy, prepare, remember, apply }
}
