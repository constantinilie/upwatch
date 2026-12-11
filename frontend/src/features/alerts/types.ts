export type AlertChannelType = 'email' | 'discord' | 'slack' | 'webhook'

/** Response of GET /alerts/channels/: the full webhook URL is never returned, only its start. */
export interface AlertChannel {
  id: number
  name: string
  channel_type: AlertChannelType
  channel_type_label: string
  target_preview: string
  is_active: boolean
  created_at: string
}

/** Body of POST /alerts/channels/. */
export interface AlertChannelInput {
  name: string
  channel_type: AlertChannelType
  target: string
}
