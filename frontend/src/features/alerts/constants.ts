import type { AlertChannelType } from './types'

export const ALERT_CHANNEL_TYPES: readonly AlertChannelType[] = [
  'email',
  'discord',
  'slack',
  'webhook',
]

export const ALERT_CHANNEL_TYPE_LABELS: Record<AlertChannelType, string> = {
  email: 'Email',
  discord: 'Discord',
  slack: 'Slack',
  webhook: 'Webhook',
}

/** Plan feature needed by every type except email (mirrors WEBHOOK_FEATURE in the API). */
export const WEBHOOK_FEATURE = 'webhook_alerts'

export const TARGET_LABELS: Record<AlertChannelType, string> = {
  email: 'Adresă de email',
  discord: 'URL webhook Discord',
  slack: 'URL webhook Slack',
  webhook: 'URL webhook',
}

export const TARGET_PLACEHOLDERS: Record<AlertChannelType, string> = {
  email: 'nume@exemplu.ro',
  discord: 'https://discord.com/api/webhooks/…',
  slack: 'https://hooks.slack.com/services/…',
  webhook: 'https://exemplu.ro/upwatch-webhook',
}

/** Where the client finds the value to paste, shown under the field. */
export const TARGET_HINTS: Record<AlertChannelType, string> = {
  email: 'Primești un email când un site cade și când revine.',
  discord: 'În Discord: Setările canalului → Integrări → Webhooks → Webhook nou → Copiază URL-ul.',
  slack:
    'Pe api.slack.com/apps: Create App → Incoming Webhooks → On → Add New Webhook → alege canalul → copiază URL-ul.',
  webhook: 'UpWatch trimite un POST cu JSON: event, monitor, incident și text.',
}
