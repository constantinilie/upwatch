export type BillingCycle = 'monthly' | 'yearly'

export interface PlanFeature {
  code: string
  name: string
}

/** One plan of the offer (GET /plans/). Prices are decimal strings, as the API sends them. */
export interface Plan {
  id: number
  code: string
  name: string
  description: string
  price_monthly: string
  price_yearly: string
  currency: string
  monthly_credits: number
  max_monitors: number
  min_check_interval_sec: number
  features: PlanFeature[]
}

/** GET /credits/ */
export interface CreditSummary {
  balance: number
  used_this_month: number
  monthly_credits: number
  /** What the client's active monitors cost in a month at their current intervals. */
  estimated_monthly_cost: number
}

export type CreditReason = 'plan_grant' | 'pack_purchase' | 'checks' | 'adjustment'

/** One line of the credit ledger (GET /credits/transactions/); `amount` is negative when spent. */
export interface CreditTransaction {
  id: number
  amount: number
  reason: CreditReason
  reason_label: string
  description: string
  invoice_number: string | null
  created_at: string
}

export interface CreditPack {
  id: number
  name: string
  credits: number
  price: string
  currency: string
}

/** Response of POST /credits/packs/<id>/buy/ */
export interface PackPurchase {
  invoice_number: string
  balance: number
}
