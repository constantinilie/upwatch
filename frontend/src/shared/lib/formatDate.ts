const dateTimeFormat = new Intl.DateTimeFormat('ro-RO', {
  dateStyle: 'medium',
  timeStyle: 'short',
})

export function formatDateTime(value: string | null, fallback = '—') {
  return value ? dateTimeFormat.format(new Date(value)) : fallback
}

const relativeFormat = new Intl.RelativeTimeFormat('ro-RO', { numeric: 'auto' })
const RELATIVE_STEPS: ReadonlyArray<[Intl.RelativeTimeFormatUnit, number]> = [
  ['second', 60],
  ['minute', 60],
  ['hour', 24],
  ['day', 30],
  ['month', 12],
]

/** "acum 5 minute", "acum 2 ore"; `now` is a parameter so a re-render can pass a fresh time. */
export function formatRelativeTime(value: string, now = Date.now()) {
  let amount = Math.round((new Date(value).getTime() - now) / 1000)
  for (const [unit, size] of RELATIVE_STEPS) {
    if (Math.abs(amount) < size) return relativeFormat.format(amount, unit)
    amount = Math.round(amount / size)
  }
  return relativeFormat.format(amount, 'year')
}
