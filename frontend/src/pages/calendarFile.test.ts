// "Add to calendar" (review S-5c, 14 Nov).
import { describe, expect, it } from 'vitest'
import { calendarFile } from './calendarFile.ts'

const BOOKING = {
  code: 'D5J',
  starts_at: '2026-11-09T15:30:00-03:30',
  ends_at: '2026-11-09T15:40:00-03:30',
  cancel_until: '2026-11-09T12:00:00-03:30',
}

describe('calendarFile', () => {
  const file = calendarFile(BOOKING, 'Monday, November 9 at 12:00 p.m.', new Date('2026-11-08T21:00:00Z'))
  // Long lines are folded (a line break, then a space): unfolded here, as calendars do.
  const lines = file.replace(/\r\n /g, '').split('\r\n')

  it('folds long lines at 75 characters', () => {
    expect(file.split('\r\n').every((line) => line.length <= 75)).toBe(true)
  })

  it('has the time in UTC, as calendars read it', () => {
    // 3:30 pm in St. John's is 7 pm UTC.
    expect(lines).toContain('DTSTART:20261109T190000Z')
    expect(lines).toContain('DTEND:20261109T191000Z')
    expect(lines).toContain('DTSTAMP:20261108T210000Z')
  })

  it('says "Pickup" and the code, never "food bank", in what others might see', () => {
    expect(lines).toContain('SUMMARY:Pickup\\, code D5J')
    const said = lines.filter((line) => line.startsWith('SUMMARY') || line.startsWith('DESCRIPTION'))
    expect(said.join(' ').toLowerCase()).not.toContain('food bank')
  })

  it('escapes commas, as the calendar standard wants', () => {
    const description = lines.find((line) => line.startsWith('DESCRIPTION:Give'))
    expect(description).toBe(
      "DESCRIPTION:Give code D5J at the counter and bring your MUN card. Can't make it? Cancel on the booking page until Monday\\, November 9 at 12:00 p.m.",
    )
  })

  it('is one whole calendar with one event and an alarm an hour before', () => {
    expect(lines[0]).toBe('BEGIN:VCALENDAR')
    expect(file.endsWith('END:VCALENDAR\r\n')).toBe(true)
    expect(lines.filter((line) => line === 'BEGIN:VEVENT')).toHaveLength(1)
    expect(lines).toContain('TRIGGER:-PT1H')
    expect(lines).toContain('UID:D5J-20261109T190000Z@campus-food-bank')
  })
})
