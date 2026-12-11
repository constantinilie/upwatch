import { useNavigate, useParams } from 'react-router'
import { useAlertChannels } from '@/features/alerts'
import { useAuth } from '@/features/auth'
import { ApiError } from '@/shared/api/ApiError'
import { getErrorMessage } from '@/shared/api/errorMessages'
import { Card } from '@/shared/components/Card'
import { PageHeader } from '@/shared/components/PageHeader'
import { Spinner } from '@/shared/components/Spinner'
import { paths } from '@/shared/config/paths'
import { MonitorForm } from '../components/MonitorForm'
import { MonitorLoadError } from '../components/MonitorLoadError'
import { MONITOR_NOT_FOUND_MESSAGE, parseMonitorId } from '../constants'
import { useMonitor, useUpdateMonitor } from '../queries'
import type { MonitorInput } from '../types'

export function MonitorEditPage() {
  const id = parseMonitorId(useParams().id)

  if (id === undefined) return <MonitorLoadError message={MONITOR_NOT_FOUND_MESSAGE} />
  return <MonitorEdit id={id} />
}

function MonitorEdit({ id }: { id: number }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const { data: monitor, isPending, isError, error } = useMonitor(id)
  const updateMonitor = useUpdateMonitor(id)
  const alertChannels = useAlertChannels()

  function handleSubmit(input: MonitorInput) {
    updateMonitor.mutate(input, { onSuccess: () => navigate(paths.monitor(id)) })
  }

  if (isPending) return <Spinner />
  if (isError) {
    const isNotFound = error instanceof ApiError && error.status === 404
    return (
      <MonitorLoadError message={isNotFound ? MONITOR_NOT_FOUND_MESSAGE : getErrorMessage(error)} />
    )
  }

  return (
    <>
      <PageHeader title="Editează monitorul" description={monitor.name} />
      <Card>
        <MonitorForm
          initialValues={{
            name: monitor.name,
            url: monitor.url,
            monitor_type: monitor.type,
            keyword: monitor.keyword,
            http_method: monitor.http_method,
            interval_sec: monitor.interval_sec,
            alert_channel_ids: monitor.alert_channel_ids,
          }}
          minIntervalSec={user?.plan?.min_check_interval_sec}
          planFeatures={user?.plan?.features}
          alertChannels={alertChannels.data}
          error={updateMonitor.error}
          isSubmitting={updateMonitor.isPending}
          submitLabel="Salvează"
          onSubmit={handleSubmit}
          onCancel={() => navigate(paths.monitor(id))}
        />
      </Card>
    </>
  )
}
