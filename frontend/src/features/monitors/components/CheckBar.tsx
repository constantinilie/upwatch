import { formatDateTime } from '@/shared/lib/formatDate'
import { DASHBOARD_CHECKS } from '../constants'
import type { RecentCheck } from '../types'
import styles from './CheckBar.module.css'

/** The last checks as thin bars, oldest on the left: green when up, red when down, grey before the first. */
export function CheckBar({ checks }: { checks: RecentCheck[] }) {
  const emptySlots = Math.max(DASHBOARD_CHECKS - checks.length, 0)
  const upCount = checks.filter((check) => check.is_up).length

  return (
    <div
      className={styles.bar}
      role="img"
      aria-label={`${upCount} din ${checks.length} verificări reușite`}
    >
      {Array.from({ length: emptySlots }, (_, index) => (
        <span key={`empty-${index}`} className={`${styles.slot} ${styles.empty}`} />
      ))}
      {checks.map((check) => (
        <span
          key={check.checked_at}
          className={`${styles.slot} ${check.is_up ? styles.up : styles.down}`}
          title={`${formatDateTime(check.checked_at)} · ${check.is_up ? 'Up' : 'Down'}${
            check.response_time_ms === null ? '' : ` · ${check.response_time_ms} ms`
          }`}
        />
      ))}
    </div>
  )
}
