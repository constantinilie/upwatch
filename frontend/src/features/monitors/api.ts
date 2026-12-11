import { api } from '@/shared/api/httpClient'
import type { Page } from '@/shared/api/pagination'
import type { Monitor, MonitorFilters, MonitorHistory, MonitorInput, MonitorSummary } from './types'

/** One page of the client's monitors, optionally filtered by status and a name / URL search. */
export function fetchMonitors(filters: MonitorFilters, signal?: AbortSignal) {
  return api.get<Page<MonitorSummary>>('/monitors/', {
    query: {
      status: filters.status,
      search: filters.search,
      sort: filters.sort,
      page: filters.page?.toString(),
    },
    signal,
  })
}

/** One of the client's monitors; 404 also when it belongs to another client. */
export function fetchMonitor(id: number, signal?: AbortSignal) {
  return api.get<MonitorSummary>(`/monitors/${id}/`, { signal })
}

/** Uptime and response time over 24 h, the latest checks and incidents of one of the client's monitors. */
export function fetchMonitorHistory(id: number, signal?: AbortSignal) {
  return api.get<MonitorHistory>(`/monitors/${id}/history/`, { signal })
}

/** Creates a monitor; plan limits are checked by the API (400 with field errors). */
export function createMonitor(input: MonitorInput) {
  return api.post<Monitor>('/monitors/', input)
}

/** Updates a monitor; the same plan rules as on create (400 with field errors, 404 if not the client's). */
export function updateMonitor(id: number, input: MonitorInput) {
  return api.put<Monitor>(`/monitors/${id}/`, input)
}

/** Deletes a monitor (soft delete on the server: its incident history is kept); 204 without body. */
export function deleteMonitor(id: number) {
  return api.delete(`/monitors/${id}/`)
}
