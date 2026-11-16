import type { PickupDay } from './api.ts'

/**
 * Days that can still be booked first, in date order, then the ones that are over or
 * closed (UX review, 15 Nov: "Booking over" filled the top of a phone's screen).
 */
export function inOrder(days: PickupDay[]): PickupDay[] {
  const done = (day: PickupDay) => day.booking_status === 'booking_over' || day.booking_status === 'day_closed'
  return [...days.filter((day) => !done(day)), ...days.filter(done)]
}
