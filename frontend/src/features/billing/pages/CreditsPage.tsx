import { getErrorMessage } from '@/shared/api/errorMessages'
import { Alert } from '@/shared/components/Alert'
import { PageHeader } from '@/shared/components/PageHeader'
import { Spinner } from '@/shared/components/Spinner'
import { formatNumber } from '@/shared/lib/formatNumber'
import { CreditBalance } from '../components/CreditBalance'
import { CreditHistoryTable } from '../components/CreditHistoryTable'
import { CreditPackCard } from '../components/CreditPackCard'
import {
  useBuyCreditPack,
  useCreditPacks,
  useCreditSummary,
  useCreditTransactions,
} from '../queries'
import type { CreditPack } from '../types'
import styles from './BillingPages.module.css'

export function CreditsPage() {
  const summary = useCreditSummary()
  const packs = useCreditPacks()
  const transactions = useCreditTransactions()
  const buyPack = useBuyCreditPack()

  function handleBuy(pack: CreditPack) {
    const question = `Cumperi ${pack.name} (${formatNumber(pack.credits)} credite) cu ${pack.price} ${pack.currency}? Plata este simulată.`
    if (!window.confirm(question)) return
    buyPack.mutate(pack.id)
  }

  return (
    <>
      <PageHeader title="Credite" description="Creditele plătesc verificările monitoarelor tale." />

      {summary.isPending ? (
        <Spinner />
      ) : summary.isError ? (
        <Alert>{getErrorMessage(summary.error)}</Alert>
      ) : (
        <CreditBalance summary={summary.data} />
      )}

      <h2 className={styles.section}>Cumpără credite</h2>
      {buyPack.isError && <Alert>{getErrorMessage(buyPack.error)}</Alert>}
      {buyPack.isSuccess && (
        <Alert tone="info">
          Credite adăugate. Factura {buyPack.data.invoice_number} a fost emisă.
        </Alert>
      )}
      {packs.isPending ? (
        <Spinner />
      ) : packs.isError ? (
        <Alert>{getErrorMessage(packs.error)}</Alert>
      ) : packs.data.length === 0 ? (
        <Alert tone="info">Momentan nu există pachete de credite.</Alert>
      ) : (
        <div className={styles.grid}>
          {packs.data.map((pack) => (
            <CreditPackCard
              key={pack.id}
              pack={pack}
              isPending={buyPack.isPending && buyPack.variables === pack.id}
              onBuy={handleBuy}
            />
          ))}
        </div>
      )}

      <h2 className={styles.section}>Istoric</h2>
      {transactions.isPending ? (
        <Spinner />
      ) : transactions.isError ? (
        <Alert>{getErrorMessage(transactions.error)}</Alert>
      ) : transactions.data.length === 0 ? (
        <Alert tone="info">Nu ai încă nicio mișcare de credite.</Alert>
      ) : (
        <CreditHistoryTable transactions={transactions.data} />
      )}
    </>
  )
}
