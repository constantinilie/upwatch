import { useNavigate, useParams } from 'react-router'
import { ApiError } from '@/shared/api/ApiError'
import { getErrorMessage } from '@/shared/api/errorMessages'
import { Alert } from '@/shared/components/Alert'
import { Button } from '@/shared/components/Button'
import { Card } from '@/shared/components/Card'
import { LinkButton } from '@/shared/components/LinkButton'
import { PageHeader } from '@/shared/components/PageHeader'
import { Spinner } from '@/shared/components/Spinner'
import { paths } from '@/shared/config/paths'
import { formatDateTime } from '@/shared/lib/formatDate'
import { formatNumber } from '@/shared/lib/formatNumber'
import { MonitorLoadError } from '../components/MonitorLoadError'
import { MonitorStatusBadge } from '../components/MonitorStatusBadge'
import { MONITOR_NOT_FOUND_MESSAGE, MONITOR_TYPE_LABELS, parseMonitorId } from '../constants'
import { useDeleteMonitor, useMonitor } from '../queries'
import styles from './MonitorDetailPage.module.css'

export function MonitorDetailPage() {
  const id = parseMonitorId(useParams().id)

  // A malformed id (e.g. /monitors/abc) is answered here, without asking the API.
  if (id === undefined) return <MonitorLoadError message={MONITOR_NOT_FOUND_MESSAGE} />
  return <MonitorDetails id={id} />
}

function MonitorDetails({ id }: { id: number }) {
  const navigate = useNavigate()
  const { data: monitor, isPending, isError, error } = useMonitor(id)
  const deleteMonitor = useDeleteMonitor()

  function handleDelete(name: string) {
    const isConfirmed = window.confirm(
      `Ștergi monitorul „${name}”? Nu va mai fi verificat, dar istoricul incidentelor se păstrează.`,
    )
    if (!isConfirmed) return
    deleteMonitor.mutate(id, { onSuccess: () => navigate(paths.monitors) })
  }

  if (isPending) return <Spinner />
  if (isError) {
    const notFound = error instanceof ApiError && error.status === 404
    return (
      <MonitorLoadError message={notFound ? MONITOR_NOT_FOUND_MESSAGE : getErrorMessage(error)} />
    )
  }

  return (
    <>
      <PageHeader
        title={monitor.name}
        description={monitor.url}
        actions={
          <>
            <LinkButton to={paths.editMonitor(monitor.id)}>Editează</LinkButton>
            <Button
              variant="danger"
              isLoading={deleteMonitor.isPending}
              onClick={() => handleDelete(monitor.name)}
            >
              Șterge
            </Button>
            <LinkButton to={paths.monitors} variant="secondary">
              Înapoi
            </LinkButton>
          </>
        }
      />
      {deleteMonitor.isError && <Alert>{getErrorMessage(deleteMonitor.error)}</Alert>}
      <Card>
        <dl className={styles.details}>
          <dt>Status</dt>
          <dd>
            <MonitorStatusBadge status={monitor.status} />
          </dd>
          <dt>Tip</dt>
          <dd>{MONITOR_TYPE_LABELS[monitor.type]}</dd>
          <dt>Interval verificare</dt>
          <dd>{monitor.interval_sec} secunde</dd>
          <dt>Cost estimat</dt>
          <dd>{formatNumber(monitor.estimated_monthly_credits)} credite pe lună</dd>
          <dt>Pe pauză</dt>
          <dd>{monitor.is_paused ? 'Da' : 'Nu'}</dd>
          <dt>Ultima verificare</dt>
          <dd>{formatDateTime(monitor.last_checked_at, 'Niciodată')}</dd>
          <dt>Incidente</dt>
          <dd>{monitor.incident_count}</dd>
        </dl>
      </Card>
    </>
  )
}
