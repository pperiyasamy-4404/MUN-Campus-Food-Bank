// "Add to calendar" on the booking page (review S-5c, 14 Nov).
//
// The page makes a small .ics file, the kind every calendar app opens, and the phone
// saves it. Nothing is sent or stored by us, so it isn't a reminder from the system
// (CONSTRAINTS.md still rules those out). The student chooses to add it.
//
// The title says "Pickup", not "Food bank": calendars are often shared or seen on a
// lock screen, and nobody needs to learn from it where the student gets food.

export type CalendarBooking = {
  code: string
  starts_at: string // "2026-11-09T15:30:00-03:30"
  ends_at: string
  cancel_until: string
}

/** "2026-11-09T15:30:00-03:30" as "20261109T190000Z": calendars read UTC with a Z. */
function utc(moment: string | Date): string {
  return new Date(moment).toISOString().replace(/[-:]/g, '').replace(/\.\d{3}/, '')
}

/** Commas, semicolons and backslashes have meanings in a calendar file, so they're escaped. */
function text(words: string): string {
  return words.replace(/\\/g, '\\\\').replace(/;/g, '\\;').replace(/,/g, '\\,').replace(/\n/g, '\\n')
}

export function calendarFile(booking: CalendarBooking, cancelUntilWords: string, now = new Date()): string {
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//Campus Food Bank//Booking//EN',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
    'BEGIN:VEVENT',
    // The same booking added twice replaces itself instead of showing twice.
    `UID:${booking.code}-${utc(booking.starts_at)}@campus-food-bank`,
    `DTSTAMP:${utc(now)}`,
    `DTSTART:${utc(booking.starts_at)}`,
    `DTEND:${utc(booking.ends_at)}`,
    `SUMMARY:${text(`Pickup, code ${booking.code}`)}`,
    `DESCRIPTION:${text(
      `Give code ${booking.code} at the counter and bring your MUN card. Can't make it? Cancel on the booking page until ${cancelUntilWords}`,
      // No full stop: the time ends in "p.m." already.
    )}`,
    // The phone's own alarm, an hour before: set by the student's calendar, not sent by us.
    'BEGIN:VALARM',
    'ACTION:DISPLAY',
    `DESCRIPTION:${text(`Pickup, code ${booking.code}`)}`,
    'TRIGGER:-PT1H',
    'END:VALARM',
    'END:VEVENT',
    'END:VCALENDAR',
  ]
  // The calendar standard (RFC 5545) wants CRLF line ends.
  return lines.map(folded).join('\r\n') + '\r\n'
}

/** A line longer than 75 characters goes on in the next line, which starts with a space (RFC 5545). */
function folded(line: string): string {
  const parts = [line.slice(0, 75)]
  for (let at = 75; at < line.length; at += 74) parts.push(' ' + line.slice(at, at + 74))
  return parts.join('\r\n')
}

/** Hand the file to the phone: it opens the calendar, or saves it. */
export function saveCalendarFile(booking: CalendarBooking, cancelUntilWords: string) {
  const blob = new Blob([calendarFile(booking, cancelUntilWords)], { type: 'text/calendar;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `pickup-${booking.starts_at.slice(0, 10)}.ics`
  document.body.append(link)
  link.click()
  link.remove()
  // A moment later, so the browser has started saving it.
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
