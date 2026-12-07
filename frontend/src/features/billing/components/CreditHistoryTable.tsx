import { formatDateTime } from '@/shared/lib/formatDate'
import { formatNumber } from '@/shared/lib/formatNumber'
import type { CreditTransaction } from '../types'
import styles from './CreditHistoryTable.module.css'

/** The credit ledger: where credits came from (+) and what spent them (-). */
export function CreditHistoryTable({ transactions }: { transactions: CreditTransaction[] }) {
  return (
    <div className={styles.wrapper}>
      <table className={styles.table}>
        <thead>
          <tr>
            <th>Data</th>
            <th>Tip</th>
            <th>Detalii</th>
            <th className={styles.numeric}>Credite</th>
          </tr>
        </thead>
        <tbody>
          {transactions.map((entry) => (
            <tr key={entry.id}>
              <td>{formatDateTime(entry.created_at)}</td>
              <td>{entry.reason_label}</td>
              <td>
                {entry.description || '—'}
                {entry.invoice_number && (
                  <span className={styles.invoice}> · factura {entry.invoice_number}</span>
                )}
              </td>
              <td className={entry.amount < 0 ? styles.spent : styles.added}>
                {entry.amount > 0 ? '+' : ''}
                {formatNumber(entry.amount)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
