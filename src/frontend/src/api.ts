export type Goal = {
  id: string
  title: string
  outcome: string
  estimated_minutes: number
  priority: number
  deadline: string
  active: boolean
}

export type GoalInput = {
  title: string
  outcome: string
  estimated_minutes: number
  priority: number
  deadline: string | null
}

export type CalendarInfo = {
  id: string
  name: string
  color: string
  selected: boolean
  writable: boolean
  primary: boolean
}

export type SmartStep = {
  title: string
  deliverable: string
  minutes: number
  due: string
}

export type Proposal = {
  goal: Goal
  start: string
  end: string
  steps: SmartStep[]
  description: string
  suggestion_source?: string
}

export type PlanInput = {
  day: string
  start_hour: number
  end_hour: number
  max_goals: number
  busy_calendar_ids: string[]
  target_calendar_id: string | null
  use_ai: boolean
}

export type PlanResponse = {
  items: Proposal[]
  skipped: string[]
  calendar_connected: boolean
  busy_calendars_checked: string[]
}

export type SheetsStatus = {
  configured: boolean
  sheet_url: string | null
  last_synced_date: string | null
  schedule: string
}

export type CalendarEvent = {
  id: string
  summary: string
  description: string
  start: string | null
  end: string | null
  url: string | null
  all_day: boolean
}

export type EnrichPreview = {
  suggestion_source?: string
  block: string
  expected_description: string
  summary: string
  start: string
  end: string
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    cache: 'no-store',
    headers: {
      ...(options.method && options.method !== 'GET'
        ? { 'X-Tool-Calendar-Request': '1' } : {}),
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.headers || {}),
    },
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    const message = typeof body.detail === 'string'
      ? body.detail
      : 'Không thể thực hiện yêu cầu. Kiểm tra backend và thử lại.'
    throw new Error(message)
  }
  return body as T
}

const post = <T>(path: string, body: unknown) =>
  request<T>(path, { method: 'POST', body: JSON.stringify(body) })

export const api = {
  health: () => request<{ ok: boolean; timezone: string; ai_available: boolean; version: string }>('/api/health'),
  auth: () => request<{ connected: boolean }>('/api/auth/status'),
  sheetsStatus: () => request<SheetsStatus>('/api/sheets/status'),
  calendars: () => request<{ items: CalendarInfo[] }>('/api/calendars'),
  goals: () => request<{ items: Goal[] }>('/api/goals'),
  addGoal: (goal: GoalInput) => post<Goal>('/api/goals', goal),
  toggleGoal: (goalId: string, active: boolean) => request<{ items: Goal[] }>(
    '/api/goals/' + encodeURIComponent(goalId),
    { method: 'PATCH', body: JSON.stringify({ active }), headers: { 'Content-Type': 'application/json' } },
  ),
  deleteGoal: (goalId: string) => request<{ deleted: boolean }>(
    '/api/goals/' + encodeURIComponent(goalId), { method: 'DELETE' },
  ),
  plan: (input: PlanInput) => post<PlanResponse>('/api/plan', input),
  createEvent: (body: {
    calendar_id: string
    goal_id: string
    start: string
    description: string
    busy_calendar_ids: string[]
  }) => post<{ id: string; url: string | null; summary: string }>('/api/calendar/events', body),
  events: (calendarId: string, day: string) => request<{ items: CalendarEvent[] }>(
    '/api/calendar/events?calendar_id=' + encodeURIComponent(calendarId) + '&day=' + encodeURIComponent(day),
  ),
  rememberTodo: (body: { title: string; description: string }) =>
    post<{ saved: boolean }>('/api/suggestions/remember', body),
  previewEnrich: (body: { calendar_id: string; event_id: string; outcome: string; use_ai: boolean }) =>
    post<EnrichPreview>('/api/calendar/enrich-preview', body),
  applyEnrich: (body: { calendar_id: string; event_id: string; expected_description: string; block: string }) =>
    post<{ updated: boolean; url: string | null }>('/api/calendar/enrich', body),
}
