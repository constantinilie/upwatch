import { Link } from 'react-router'
import { paths } from '@/shared/config/paths'
import { formatNumber } from '@/shared/lib/formatNumber'
import type { CreditSummary } from '../types'
import styles from './CreditBalance.module.css'

interface CreditBalanceProps {
  summary: CreditSummary
  /** Shows the "Cumpără credite" link (hidden on the credits page itself). */
  hasBuyLink?: boolean
}

/** The balance, a bar of this month's usage and a warning when credits will not last. */
export function CreditBalance({ summary, hasBuyLink = false }: CreditBalanceProps) {
  const { balance, used_this_month, monthly_credits, estimated_monthly_cost } = summary
  const total = balance + used_this_month
  const usedPercent = total > 0 ? Math.min(100, Math.round((used_this_month / total) * 100)) : 100
  const isEmpty = balance <= 0
  const willRunOut = !isEmpty && estimated_monthly_cost > monthly_credits + balance

  return (
    <div className={styles.box}>
      <div className={styles.row}>
        <div>
          <span className={styles.balance}>{formatNumber(balance)}</span>{' '}
          <span className={styles.unit}>credite disponibile</span>
        </div>
        {hasBuyLink && <Link to={paths.credits}>Cumpără credite</Link>}
      </div>
      <div
        className={styles.bar}
        role="progressbar"
        aria-label="Credite folosite luna aceasta"
        aria-valuenow={usedPercent}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div className={styles.fill} style={{ width: `${usedPercent}%` }} />
      </div>
      <p className={styles.details}>
        Folosite luna aceasta: {formatNumber(used_this_month)} · Planul adaugă{' '}
        {formatNumber(monthly_credits)} pe lună · Monitoarele active consumă cca.{' '}
        {formatNumber(estimated_monthly_cost)} pe lună
      </p>
      {isEmpty && (
        <p className={styles.warning} role="alert">
          Nu mai ai credite: verificările sunt oprite până primești credite noi.
        </p>
      )}
      {willRunOut && (
        <p className={styles.warning}>
          La intervalele actuale, creditele nu ajung până la sfârșitul lunii.
        </p>
      )}
    </div>
  )
}
