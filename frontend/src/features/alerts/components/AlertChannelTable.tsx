import { Button } from '@/shared/components/Button'
import type { AlertChannel } from '../types'
import styles from './AlertChannelTable.module.css'

interface AlertChannelTableProps {
  channels: AlertChannel[]
  /** The channel whose test / delete request is running, so only its buttons show the spinner. */
  busyChannelId?: number
  onTest: (channel: AlertChannel) => void
  onDelete: (channel: AlertChannel) => void
}

export function AlertChannelTable({
  channels,
  busyChannelId,
  onTest,
  onDelete,
}: AlertChannelTableProps) {
  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Nume</th>
            <th>Tip</th>
            <th>Destinație</th>
            <th>
              <span className={styles.hidden}>Acțiuni</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {channels.map((channel) => (
            <tr key={channel.id}>
              <td className={styles.name}>{channel.name}</td>
              <td>{channel.channel_type_label}</td>
              <td className={styles.target}>{channel.target_preview}</td>
              <td>
                <div className={styles.actions}>
                  <Button
                    variant="secondary"
                    disabled={busyChannelId !== undefined}
                    isLoading={busyChannelId === channel.id}
                    onClick={() => onTest(channel)}
                  >
                    Trimite un test
                  </Button>
                  <Button
                    variant="danger"
                    disabled={busyChannelId !== undefined}
                    onClick={() => onDelete(channel)}
                  >
                    Șterge
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
