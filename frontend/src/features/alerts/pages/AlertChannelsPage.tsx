import { useAuth } from '@/features/auth'
import { getErrorMessage } from '@/shared/api/errorMessages'
import { Alert } from '@/shared/components/Alert'
import { Card } from '@/shared/components/Card'
import { PageHeader } from '@/shared/components/PageHeader'
import { Spinner } from '@/shared/components/Spinner'
import { AlertChannelForm } from '../components/AlertChannelForm'
import { AlertChannelTable } from '../components/AlertChannelTable'
import { WEBHOOK_FEATURE } from '../constants'
import {
  useAlertChannels,
  useCreateAlertChannel,
  useDeleteAlertChannel,
  useTestAlertChannel,
} from '../queries'
import type { AlertChannel, AlertChannelInput } from '../types'
import styles from './AlertChannelsPage.module.css'

export function AlertChannelsPage() {
  const { user } = useAuth()
  const channels = useAlertChannels()
  const createChannel = useCreateAlertChannel()
  const deleteChannel = useDeleteAlertChannel()
  const testChannel = useTestAlertChannel()
  const canUseWebhooks = user?.plan?.features.includes(WEBHOOK_FEATURE) ?? false
  const busyChannelId = testChannel.isPending
    ? testChannel.variables
    : deleteChannel.isPending
      ? deleteChannel.variables
      : undefined
  const testedName = channels.data?.find((channel) => channel.id === testChannel.variables)?.name

  function handleCreate(input: AlertChannelInput, reset: () => void) {
    createChannel.mutate(input, { onSuccess: reset })
  }

  function handleDelete(channel: AlertChannel) {
    if (!window.confirm(`Ștergi canalul „${channel.name}”? Nu vei mai primi alerte pe el.`)) return
    testChannel.reset()
    deleteChannel.mutate(channel.id)
  }

  return (
    <>
      <PageHeader
        title="Alerte"
        description="Unde primești un mesaj când un site cade și când își revine."
      />

      {channels.isPending ? (
        <Spinner />
      ) : channels.isError ? (
        <Alert>{getErrorMessage(channels.error)}</Alert>
      ) : channels.data.length === 0 ? (
        <Alert tone="info">
          Nu ai niciun canal. Adaugă unul mai jos ca să afli imediat când un site cade.
        </Alert>
      ) : (
        <>
          {testChannel.isSuccess && (
            <Alert tone="info">Mesajul de test a fost trimis pe „{testedName}”. Verifică-l.</Alert>
          )}
          {testChannel.isError && <Alert>{getErrorMessage(testChannel.error)}</Alert>}
          {deleteChannel.isError && <Alert>{getErrorMessage(deleteChannel.error)}</Alert>}
          <AlertChannelTable
            channels={channels.data}
            busyChannelId={busyChannelId}
            onTest={(channel) => testChannel.mutate(channel.id)}
            onDelete={handleDelete}
          />
        </>
      )}

      <h2 className={styles.section}>Canal nou</h2>
      <Card>
        <AlertChannelForm
          canUseWebhooks={canUseWebhooks}
          error={createChannel.error}
          isSubmitting={createChannel.isPending}
          onSubmit={handleCreate}
        />
      </Card>
      <p className={styles.note}>
        Un canal nou primește alertele tuturor monitoarelor tale. Poți alege canalele fiecărui
        monitor din pagina de editare a monitorului.
      </p>
    </>
  )
}
