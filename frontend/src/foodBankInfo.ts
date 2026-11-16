// The Campus Food Bank's own public details, from its page on mun.ca (copied 15 Nov).
// One place for them: the footer on every page and Your booking use these.
// The weekly hours aren't here: they come from the settings (GET /api/pickup-hours),
// so they change when the coordinator changes them.

export const FOOD_BANK = {
  room: 'Room CA1000, Global Learning Centre',
  detail: 'Basement, next to the elevator',
  email: 'foodbank@mun.ca',
} as const
