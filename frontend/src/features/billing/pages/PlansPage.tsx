import { useState } from 'react'
import { useAuth } from '@/features/auth'
import { getErrorMessage } from '@/shared/api/errorMessages'
import { Alert } from '@/shared/components/Alert'
import { Button } from '@/shared/components/Button'
import { PageHeader } from '@/shared/components/PageHeader'
import { Spinner } from '@/shared/components/Spinner'
import { PlanCard } from '../components/PlanCard'
import { usePlans, useSubscribeToPlan } from '../queries'
import type { BillingCycle, Plan } from '../types'
import styles from './BillingPages.module.css'

export function PlansPage() {
  const { user } = useAuth()
  const [billingCycle, setBillingCycle] = useState<BillingCycle>('monthly')
  const { data: plans, isPending, isError, error } = usePlans()
  const subscribe = useSubscribeToPlan()

  function handleChoose(plan: Plan) {
    const price = billingCycle === 'yearly' ? plan.price_yearly : plan.price_monthly
    const cost = Number(price) === 0 ? 'gratuit' : `${price} ${plan.currency} (plată simulată)`
    if (!window.confirm(`Treci pe planul ${plan.name}? Cost: ${cost}.`)) return
    subscribe.mutate({ planId: plan.id, billingCycle })
  }

  const currentCode = user?.plan?.code
  const isCurrent = (plan: Plan) =>
    plan.code === currentCode &&
    (Number(plan.price_monthly) === 0 || user?.plan?.billing_cycle === billingCycle)

  return (
    <>
      <PageHeader
        title="Planuri"
        description="Fiecare plan adaugă credite lunar; fiecare verificare a unui monitor consumă credite."
        actions={
          <div className={styles.toggle} role="group" aria-label="Ciclu de facturare">
            <Button
              variant={billingCycle === 'monthly' ? 'primary' : 'secondary'}
              aria-pressed={billingCycle === 'monthly'}
              onClick={() => setBillingCycle('monthly')}
            >
              Lunar
            </Button>
            <Button
              variant={billingCycle === 'yearly' ? 'primary' : 'secondary'}
              aria-pressed={billingCycle === 'yearly'}
              onClick={() => setBillingCycle('yearly')}
            >
              Anual
            </Button>
          </div>
        }
      />
      {subscribe.isError && <Alert>{getErrorMessage(subscribe.error)}</Alert>}
      {subscribe.isSuccess && <Alert tone="info">Planul a fost schimbat.</Alert>}
      {isPending ? (
        <Spinner />
      ) : isError ? (
        <Alert>{getErrorMessage(error)}</Alert>
      ) : (
        <div className={styles.grid}>
          {plans.map((plan) => (
            <PlanCard
              key={plan.id}
              plan={plan}
              billingCycle={billingCycle}
              isCurrent={isCurrent(plan)}
              isPending={subscribe.isPending && subscribe.variables.planId === plan.id}
              onChoose={handleChoose}
            />
          ))}
        </div>
      )}
    </>
  )
}
