const BANGKOK = 'Asia/Ho_Chi_Minh'

export function todayVN(): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: BANGKOK, year: 'numeric', month: '2-digit', day: '2-digit',
  }).formatToParts(new Date())
  const value = (type: string) => parts.find((p) => p.type === type)?.value || ''
  return [value('year'), value('month'), value('day')].join('-')
}

export function shiftDay(day: string, delta: number): string {
  const date = new Date(day + 'T12:00:00Z')
  date.setUTCDate(date.getUTCDate() + delta)
  return date.toISOString().slice(0, 10)
}

export function dayHeading(day: string): string {
  return new Intl.DateTimeFormat('vi-VN', {
    weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
    timeZone: BANGKOK,
  }).format(new Date(day + 'T12:00:00+07:00'))
}

export function timeVN(iso: string): string {
  return new Intl.DateTimeFormat('vi-VN', {
    hour: '2-digit', minute: '2-digit', hourCycle: 'h23', timeZone: BANGKOK,
  }).format(new Date(iso))
}

export function minutesLabel(minutes: number): string {
  if (minutes < 60) return minutes + ' phút'
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return hours + ' giờ' + (rest ? ' ' + rest + ' phút' : '')
}
