import { onlyIfSaying } from './backupTools.ts'
import type { Line } from './chooseFoodLine.ts'

// Split out of ChooseFood.tsx (review M3, 15 Nov). Unchanged.

/**
 * The backups in order, while choosing them (14 Nov, option 2): a row of small photo
 * chips, numbered. If something is gone at packing, these fill the gap in order (U2, U4).
 * The arrows change the order; ✕ takes one off. The Backup buttons on the cards add them.
 *
 * Packing never gives a second of an item (with the sample limit of 1), so another
 * variety of something chosen (Corn flakes, with Bran flakes chosen) only fills in if
 * that pick runs out. The chip says so. The rule itself doesn't change.
 */
export function BackupOrder({
  ranked,
  limit,
  replaces,
  onChange,
}: {
  ranked: Line[]
  limit: number
  replaces: (line: Line) => string[]
  onChange: (ids: number[]) => void
}) {
  const ids = ranked.map((line) => line.variety.id)
  const move = (from: number, to: number) => {
    const reordered = [...ids]
    const [moved] = reordered.splice(from, 1)
    reordered.splice(to, 0, moved)
    onChange(reordered)
  }

  return (
    <section className="backup-order" aria-labelledby="backup-order-title">
      <h2 id="backup-order-title" className="backup-order-title">
        Your backups, in order
      </h2>
      <p className="muted backup-order-help">
        If something you chose is gone when your bag is packed, the volunteer uses backup 1 first, then 2, and so on.
        Tap <strong>Backup</strong> on any food below, up to {limit}.
      </p>
      {ranked.length === 0 ? (
        <p className="backup-order-empty">No backups yet.</p>
      ) : (
        <ol className="backup-chips">
          {ranked.map((line, index) => {
            const only = replaces(line)
            return (
              <li key={line.variety.id} className="backup-chip">
                <span className="backup-chip-number" aria-hidden="true">
                  {index + 1}
                </span>
                {line.photoUrl ? (
                  <img className="backup-chip-photo" src={line.photoUrl} alt="" />
                ) : (
                  <span className="backup-chip-photo" aria-hidden="true" />
                )}
                <span className="backup-chip-text">
                  <span className="backup-chip-name">{line.variety.name}</span>
                  {only.length > 0 && <span className="backup-only">{onlyIfSaying(only)}</span>}
                </span>
                <span className="backup-chip-tools">
                  <button
                    type="button"
                    className="chip-tool"
                    disabled={index === 0}
                    onClick={() => move(index, index - 1)}
                    aria-label={`Move ${line.variety.name} earlier`}
                  >
                    ‹
                  </button>
                  <button
                    type="button"
                    className="chip-tool"
                    disabled={index === ranked.length - 1}
                    onClick={() => move(index, index + 1)}
                    aria-label={`Move ${line.variety.name} later`}
                  >
                    ›
                  </button>
                  <button
                    type="button"
                    className="chip-tool"
                    onClick={() => onChange(ids.filter((id) => id !== line.variety.id))}
                    aria-label={`Remove ${line.variety.name} from your backups`}
                  >
                    ✕
                  </button>
                </span>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}
