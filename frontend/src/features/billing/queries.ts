import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { authKeys } from '@/features/auth'
import {
  buyCreditPack,
  fetchCreditPacks,
  fetchCreditSummary,
  fetchCreditTransactions,
  fetchPlans,
  subscribeToPlan,
} from './api'
import type { BillingCycle } from './types'

/** Cache keys for plans and credits, defined once and reused for invalidation. */
export const billingKeys = {
  plans: ['plans'] as const,
  credits: ['credits'] as const,
  creditSummary: ['credits', 'summary'] as const,
  creditTransactions: ['credits', 'transactions'] as const,
  creditPacks: ['credits', 'packs'] as const,
}

export function usePlans() {
  return useQuery({
    queryKey: billingKeys.plans,
    queryFn: ({ signal }) => fetchPlans(signal),
    // The offer rarely changes (the API caches it too).
    staleTime: 10 * 60 * 1000,
  })
}

export function useCreditSummary() {
  return useQuery({
    queryKey: billingKeys.creditSummary,
    queryFn: ({ signal }) => fetchCreditSummary(signal),
  })
}

export function useCreditTransactions() {
  return useQuery({
    queryKey: billingKeys.creditTransactions,
    queryFn: ({ signal }) => fetchCreditTransactions(signal),
  })
}

export function useCreditPacks() {
  return useQuery({
    queryKey: billingKeys.creditPacks,
    queryFn: ({ signal }) => fetchCreditPacks(signal),
  })
}

export function useSubscribeToPlan() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ planId, billingCycle }: { planId: number; billingCycle: BillingCycle }) =>
      subscribeToPlan(planId, billingCycle),
    // The plan (with its limits and features) lives in /auth/me/; a new plan also adds credits.
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: authKeys.currentUser })
      void queryClient.invalidateQueries({ queryKey: billingKeys.credits })
    },
  })
}

export function useBuyCreditPack() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: buyCreditPack,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: billingKeys.credits }),
  })
}
