import { Button } from '@/shared/components/Button'
import { formatNumber } from '@/shared/lib/formatNumber'
import type { CreditPack } from '../types'
import styles from './CreditPackCard.module.css'

interface CreditPackCardProps {
  pack: CreditPack
  isPending: boolean
  onBuy: (pack: CreditPack) => void
}

export function CreditPackCard({ pack, isPending, onBuy }: CreditPackCardProps) {
  return (
    <article className={styles.card}>
      <h3 className={styles.name}>{pack.name}</h3>
      <p className={styles.credits}>{formatNumber(pack.credits)} credite</p>
      <p className={styles.price}>
        {pack.price} {pack.currency}
      </p>
      <Button variant="secondary" isLoading={isPending} onClick={() => onBuy(pack)}>
        Cumpără
      </Button>
    </article>
  )
}
