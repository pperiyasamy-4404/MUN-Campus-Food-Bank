// The Campus Food Bank's own public details, from its page on mun.ca (copied 15 Nov).
// One place for them: the footer on every page and Your booking use these.
// The weekly hours aren't here: they come from the settings (GET /api/pickup-hours),
// so they change when the coordinator changes them.

export const FOOD_BANK = {
  where: 'Basement of the Global Learning Centre (formerly Corte Real), Burton’s Pond Apartments',
  room: 'Room CA1000, next to the elevator',
  campusMap: 'Building 40B on the St. John’s campus map',
  email: 'foodbank@mun.ca',
  weather: 'Closed when the St. John’s campus closes for bad weather.',
  donations: 'To donate, email to set up a time outside client hours: there are often lineups then.',
} as const
