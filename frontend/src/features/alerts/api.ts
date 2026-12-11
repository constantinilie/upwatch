import { api } from '@/shared/api/httpClient'
import type { AlertChannel, AlertChannelInput } from './types'

export function fetchAlertChannels(signal?: AbortSignal) {
  return api.get<AlertChannel[]>('/alerts/channels/', { signal })
}

/** Creates a channel and links it to all of the client's monitors; plan limits give a 400. */
export function createAlertChannel(input: AlertChannelInput) {
  return api.post<AlertChannel>('/alerts/channels/', input)
}

export function deleteAlertChannel(id: number) {
  return api.delete(`/alerts/channels/${id}/`)
}

/** Sends a test message now; a delivery error comes back as a 400. */
export function testAlertChannel(id: number) {
  return api.post<{ detail: string }>(`/alerts/channels/${id}/test/`, {})
}
