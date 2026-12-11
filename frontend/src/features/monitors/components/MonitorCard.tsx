import { Link } from 'react-router'
import { paths } from '@/shared/config/paths'
import { formatRelativeTime } from '@/shared/lib/formatDate'
import { MONITOR_TYPE_LABELS } from '../constants'
import type { MonitorSummary } from '../types'
import { CheckBar } from './CheckBar'
import styles from './MonitorCard.module.css'
import { MonitorStatusBadge } from './MonitorStatusBadge'

function hostOf(url: string) {
  try {
    return new URL(url).host
  } catch {
    return url
  }
}

/** One dashboard card: status, average response time and the last checks of a monitor. */
export function MonitorCard({ monitor }: { monitor: MonitorSummary }) {
  const checks = monitor.recent_checks
  const oldest = checks[0]
  const newest = checks.at(-1)

  return (
    <article className={styles.card}>
      <header className={styles.header}>
        <div className={styles.title}>
          <Link to={paths.monitor(monitor.id)} className={styles.name}>
            {monitor.name}
          </Link>
          <span className={styles.meta}>
            {MONITOR_TYPE_LABELS[monitor.type]} · {hostOf(monitor.url)}
          </span>
        </div>
        <MonitorStatusBadge status={monitor.status} />
      </header>

      <p className={styles.response}>
        {monitor.avg_response_ms === null ? '—' : `~${monitor.avg_response_ms} ms`}
      </p>
      <CheckBar checks={checks} />
      <footer className={styles.footer}>
        {oldest && newest ? (
          <>
            <span>{formatRelativeTime(oldest.checked_at)}</span>
            <span>{formatRelativeTime(newest.checked_at)}</span>
          </>
        ) : (
          <span>{monitor.is_paused ? 'Pe pauză' : 'Încă nu a fost verificat'}</span>
        )}
      </footer>
    </article>
  )
}
