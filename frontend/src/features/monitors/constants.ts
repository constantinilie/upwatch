import type { HttpMethod, IncidentStatus, MonitorSort, MonitorStatus, MonitorType } from './types'

export const MONITOR_STATUS_LABELS: Record<MonitorStatus, string> = {
  pending: 'În așteptare',
  up: 'Up',
  down: 'Down',
  paused: 'Pe pauză',
}

export const MONITOR_TYPE_LABELS: Record<MonitorType, string> = {
  http: 'HTTP',
  keyword: 'Keyword',
  ssl: 'Certificat SSL',
}

/** The plan feature each monitor type needs (types not listed are in every plan). */
export const MONITOR_TYPE_FEATURE: Partial<Record<MonitorType, string>> = {
  keyword: 'keyword_monitoring',
  ssl: 'ssl_monitoring',
}

// Mirrors CHECK_COST in the API (credits/models.py); used only for the estimate shown in the form.
const CHECK_COST: Record<MonitorType, number> = { http: 1, keyword: 2, ssl: 1 }
const SECONDS_PER_MONTH = 30 * 24 * 3600

/** Credits a monitor spends in a 30-day month at this interval. */
export function estimateMonthlyCredits(type: MonitorType, intervalSec: number) {
  if (!Number.isFinite(intervalSec) || intervalSec <= 0) return 0
  return CHECK_COST[type] * Math.floor(SECONDS_PER_MONTH / intervalSec)
}

export const HTTP_METHODS: readonly HttpMethod[] = ['GET', 'HEAD', 'POST']

export const MONITOR_STATUSES = Object.keys(MONITOR_STATUS_LABELS) as MonitorStatus[]
export const MONITOR_TYPES = Object.keys(MONITOR_TYPE_LABELS) as MonitorType[]

export const MONITOR_SORT_LABELS: Record<MonitorSort, string> = {
  name: 'Nume',
  status: 'Status (cele căzute primele)',
  last_checked: 'Ultima verificare',
}
export const MONITOR_SORTS = Object.keys(MONITOR_SORT_LABELS) as MonitorSort[]

/** How many bars a dashboard card draws (mirrors DASHBOARD_CHECKS in the API). */
export const DASHBOARD_CHECKS = 40

export const MONITOR_NOT_FOUND_MESSAGE = 'Monitorul nu există sau nu îți aparține.'

/** A status from untrusted text (URL, <select>), or undefined when it is not a known status. */
export function parseMonitorStatus(value: string | null | undefined): MonitorStatus | undefined {
  return MONITOR_STATUSES.find((status) => status === value)
}

/** A sort from the URL, or undefined (= by name) when it is not a known sort. */
export function parseMonitorSort(value: string | null | undefined): MonitorSort | undefined {
  return MONITOR_SORTS.find((sort) => sort === value)
}

/** A monitor id from the URL, or undefined when it is malformed (e.g. /monitors/abc). */
export function parseMonitorId(value: string | undefined): number | undefined {
  const id = Number(value)
  return Number.isInteger(id) && id > 0 ? id : undefined
}

export const INCIDENT_STATUS_LABELS: Record<IncidentStatus, string> = {
  ongoing: 'În desfășurare',
  resolved: 'Rezolvat',
}

/** 3725 → "1 h 2 min"; under a minute → "45 s". */
export function formatDuration(seconds: number) {
  if (seconds < 60) return `${seconds} s`
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  return hours ? `${hours} h ${minutes} min` : `${minutes} min`
}
