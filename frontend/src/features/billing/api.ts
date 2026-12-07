import { api } from '@/shared/api/httpClient'
import type {
  BillingCycle,
  CreditPack,
  CreditSummary,
  CreditTransaction,
  PackPurchase,
  Plan,
} from './types'

/** The active plans with credits, limits and features (public endpoint). */
export function fetchPlans(signal?: AbortSignal) {
  return api.get<Plan[]>('/plans/', { signal })
}

/** Switches the client to a plan; a paid plan issues a (simulated) invoice and adds its credits. */
export function subscribeToPlan(planId: number, billingCycle: BillingCycle) {
  return api.post<{ plan: string; billing_cycle: BillingCycle }>(`/plans/${planId}/subscribe/`, {
    billing_cycle: billingCycle,
  })
}

export function fetchCreditSummary(signal?: AbortSignal) {
  return api.get<CreditSummary>('/credits/', { signal })
}

export function fetchCreditTransactions(signal?: AbortSignal) {
  return api.get<CreditTransaction[]>('/credits/transactions/', { signal })
}

export function fetchCreditPacks(signal?: AbortSignal) {
  return api.get<CreditPack[]>('/credits/packs/', { signal })
}

/** Buys a credit pack (simulated payment); the credits are added right away. */
export function buyCreditPack(packId: number) {
  return api.post<PackPurchase>(`/credits/packs/${packId}/buy/`, {})
}
