// Every time on screen is Newfoundland time, wherever the browser is (T1).
// A student whose laptop is still set to Toronto time still sees 3:30 pm.
const NEWFOUNDLAND = 'America/St_Johns'

const clock = new Intl.DateTimeFormat('en-CA', {
  timeZone: NEWFOUNDLAND,
  hour: 'numeric',
  minute: '2-digit',
})

const dayAndClock = new Intl.DateTimeFormat('en-CA', {
  timeZone: NEWFOUNDLAND,
  weekday: 'long',
  month: 'long',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
})

// A pickup date has no time of day, like "2026-11-09". It is read as midnight UTC
// and shown in UTC. Shown in Newfoundland time instead, midnight UTC would be
// 8:30 pm the evening before, and Monday would show as Sunday.
const dateOnly = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'UTC',
  weekday: 'long',
  month: 'long',
  day: 'numeric',
})

/** "3:30 p.m." */
export function showClock(moment: string): string {
  return clock.format(new Date(moment))
}

/** "Sunday, November 8 at 5:00 p.m." */
export function showDayAndClock(moment: string): string {
  return dayAndClock.format(new Date(moment))
}

/** "Monday, November 9" */
/** Today's date in Newfoundland, like "2026-11-12", for the top of a date box. */
export function todayInNewfoundland(): string {
  // en-CA writes dates as 2026-11-12.
  return new Intl.DateTimeFormat('en-CA', { timeZone: NEWFOUNDLAND }).format(new Date())
}

/** 1 for Monday to 7 for Sunday, for a date like 2026-11-19, like the server's weekly hours. */
export function isoWeekday(date: string): number {
  const day = new Date(`${date}T12:00:00Z`).getUTCDay()
  return day === 0 ? 7 : day
}

export function showDate(date: string): string {
  return dateOnly.format(new Date(`${date}T00:00:00Z`))
}

const dayOnly = new Intl.DateTimeFormat('en-CA', {
  timeZone: NEWFOUNDLAND,
  weekday: 'long',
  month: 'long',
  day: 'numeric',
})

/** "Tuesday, November 10": the Newfoundland date of an exact moment. */
export function showDay(moment: string): string {
  return dayOnly.format(new Date(moment))
}
