import { formatDateTime } from '@/shared/lib/formatDate'
import { INCIDENT_STATUS_LABELS, formatDuration } from '../constants'
import type { Incident } from '../types'
import styles from './MonitorTable.module.css'

/** The latest incidents (periods when the site was down), newest first. */
export function IncidentTable({ incidents }: { incidents: Incident[] }) {
  if (incidents.length === 0) return <p>Niciun incident. Site-ul nu a căzut până acum.</p>

  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Început</th>
            <th>Status</th>
            <th>Cauză</th>
            <th>Rezolvat la</th>
            <th className={styles.numeric}>Durată</th>
          </tr>
        </thead>
        <tbody>
          {incidents.map((incident) => (
            <tr key={incident.id}>
              <td>{formatDateTime(incident.started_at)}</td>
              <td>{INCIDENT_STATUS_LABELS[incident.status]}</td>
              <td>{incident.cause || '—'}</td>
              <td>{formatDateTime(incident.resolved_at)}</td>
              <td className={styles.numeric}>
                {incident.duration_sec === null ? '—' : formatDuration(incident.duration_sec)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
