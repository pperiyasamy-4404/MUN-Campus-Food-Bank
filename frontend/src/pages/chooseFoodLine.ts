import type { Variety } from '../api.ts'

/** One variety on the food page, with its item: what ChooseFood, ConfirmBooking and BackupOrder share. */
export type Line = { variety: Variety; item: string; itemKey: string; photoUrl: string | null }
