import { formatDateTime } from '@/shared/lib/formatDate'
import type { CheckResult } from '../types'
import { MonitorStatusBadge } from './MonitorStatusBadge'
import styles from './MonitorTable.module.css'

/** The latest checks of a monitor, newest first. */
export function CheckTable({ checks }: { checks: CheckResult[] }) {
  if (checks.length === 0) return <p>Monitorul nu a fost verificat încă.</p>

  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Verificat la</th>
            <th>Rezultat</th>
            <th className={styles.numeric}>Cod HTTP</th>
            <th className={styles.numeric}>Timp răspuns</th>
            <th>Eroare</th>
          </tr>
        </thead>
        <tbody>
          {checks.map((check) => (
            <tr key={check.id}>
              <td>{formatDateTime(check.checked_at)}</td>
              <td>
                <MonitorStatusBadge status={check.is_up ? 'up' : 'down'} />
              </td>
              <td className={styles.numeric}>{check.status_code ?? '—'}</td>
              <td className={styles.numeric}>
                {check.response_time_ms === null ? '—' : `${check.response_time_ms} ms`}
              </td>
              <td>{check.error_message || '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
