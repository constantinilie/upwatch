import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createMonitor,
  deleteMonitor,
  fetchMonitor,
  fetchMonitorHistory,
  fetchMonitors,
  updateMonitor,
} from './api'
import type { MonitorFilters, MonitorInput } from './types'

// The check engine runs every 30 s; the dashboard and the history refresh at the same pace.
const CHECK_REFRESH_MS = 30_000

/** Cache keys for monitors, defined once and reused for invalidation. */
export const monitorKeys = {
  all: ['monitors'] as const,
  list: (filters: MonitorFilters) => [...monitorKeys.all, 'list', filters] as const,
  detail: (id: number) => [...monitorKeys.all, 'detail', id] as const,
  history: (id: number) => [...monitorKeys.all, 'history', id] as const,
}

export function useMonitors(filters: MonitorFilters) {
  return useQuery({
    queryKey: monitorKeys.list(filters),
    queryFn: ({ signal }) => fetchMonitors(filters, signal),
    // Keep showing the previous results while a new filter loads, instead of a spinner.
    placeholderData: keepPreviousData,
    refetchInterval: CHECK_REFRESH_MS,
  })
}

export function useMonitor(id: number) {
  return useQuery({
    queryKey: monitorKeys.detail(id),
    queryFn: ({ signal }) => fetchMonitor(id, signal),
  })
}

export function useMonitorHistory(id: number) {
  return useQuery({
    queryKey: monitorKeys.history(id),
    queryFn: ({ signal }) => fetchMonitorHistory(id, signal),
    refetchInterval: CHECK_REFRESH_MS,
  })
}

export function useCreateMonitor() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createMonitor,
    // Lists and counters change after a create, so every monitor query is refetched.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: monitorKeys.all }),
  })
}

export function useUpdateMonitor(id: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: MonitorInput) => updateMonitor(id, input),
    // The detail and every list that may show this monitor are refetched.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: monitorKeys.all }),
  })
}

export function useDeleteMonitor() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteMonitor,
    onSuccess: (_data, id) => {
      // Lists are refetched; the detail is only marked stale (no refetch now, it would 404
      // while the page is still open) so a later visit asks the API again.
      void queryClient.invalidateQueries({ queryKey: [...monitorKeys.all, 'list'] })
      void queryClient.invalidateQueries({ queryKey: monitorKeys.detail(id), refetchType: 'none' })
    },
  })
}
