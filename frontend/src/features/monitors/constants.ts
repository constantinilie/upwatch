import type { HttpMethod, MonitorStatus, MonitorType } from './types'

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

export const HTTP_METHODS: readonly HttpMethod[] = ['GET', 'HEAD', 'POST']

export const MONITOR_STATUSES = Object.keys(MONITOR_STATUS_LABELS) as MonitorStatus[]
export const MONITOR_TYPES = Object.keys(MONITOR_TYPE_LABELS) as MonitorType[]

export const MONITOR_NOT_FOUND_MESSAGE = 'Monitorul nu există sau nu îți aparține.'

/** A status from untrusted text (URL, <select>), or undefined when it is not a known status. */
export function parseMonitorStatus(value: string | null | undefined): MonitorStatus | undefined {
  return MONITOR_STATUSES.find((status) => status === value)
}

/** A monitor id from the URL, or undefined when it is malformed (e.g. /monitors/abc). */
export function parseMonitorId(value: string | undefined): number | undefined {
  const id = Number(value)
  return Number.isInteger(id) && id > 0 ? id : undefined
}
