import { Button } from '@/shared/components/Button'
import { formatNumber } from '@/shared/lib/formatNumber'
import type { BillingCycle, Plan } from '../types'
import styles from './PlanCard.module.css'

interface PlanCardProps {
  plan: Plan
  billingCycle: BillingCycle
  isCurrent: boolean
  isPending: boolean
  onChoose: (plan: Plan) => void
}

/** One plan of the offer: price, credits, limits, features and the button to switch to it. */
export function PlanCard({ plan, billingCycle, isCurrent, isPending, onChoose }: PlanCardProps) {
  const price = billingCycle === 'yearly' ? plan.price_yearly : plan.price_monthly
  const isFree = Number(plan.price_monthly) === 0

  return (
    <article className={isCurrent ? `${styles.card} ${styles.current}` : styles.card}>
      <h2 className={styles.name}>{plan.name}</h2>
      <p className={styles.description}>{plan.description}</p>
      <p className={styles.price}>
        {isFree ? 'Gratuit' : `${price} ${plan.currency}`}
        {!isFree && <span> / {billingCycle === 'yearly' ? 'an' : 'lună'}</span>}
      </p>
      <ul className={styles.list}>
        <li>
          <strong>{formatNumber(plan.monthly_credits)}</strong> credite pe lună
        </li>
        <li>Până la {plan.max_monitors} monitoare</li>
        <li>Verificare la minim {plan.min_check_interval_sec} secunde</li>
        {plan.features.map((feature) => (
          <li key={feature.code}>{feature.name}</li>
        ))}
      </ul>
      {isCurrent ? (
        <p className={styles.badge}>Planul tău</p>
      ) : (
        <Button isLoading={isPending} onClick={() => onChoose(plan)}>
          Alege {plan.name}
        </Button>
      )}
    </article>
  )
}
