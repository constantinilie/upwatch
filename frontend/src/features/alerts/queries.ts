import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createAlertChannel, deleteAlertChannel, fetchAlertChannels, testAlertChannel } from './api'

export const alertKeys = {
  all: ['alerts'] as const,
  channels: () => [...alertKeys.all, 'channels'] as const,
}

// Channels are linked to monitors, so monitor data (alert_channel_ids) changes with them.
const MONITOR_KEYS = ['monitors'] as const

export function useAlertChannels() {
  return useQuery({
    queryKey: alertKeys.channels(),
    queryFn: ({ signal }) => fetchAlertChannels(signal),
  })
}

export function useCreateAlertChannel() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: createAlertChannel,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: alertKeys.all })
      void queryClient.invalidateQueries({ queryKey: MONITOR_KEYS })
    },
  })
}

export function useDeleteAlertChannel() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteAlertChannel,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: alertKeys.all })
      void queryClient.invalidateQueries({ queryKey: MONITOR_KEYS })
    },
  })
}

export function useTestAlertChannel() {
  return useMutation({ mutationFn: testAlertChannel })
}
