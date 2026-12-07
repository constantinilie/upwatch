import { useSearchParams } from 'react-router'
import { useAuth } from '@/features/auth'
import { CreditBalance, useCreditSummary } from '@/features/billing'
import { getErrorMessage } from '@/shared/api/errorMessages'
import { parsePageNumber } from '@/shared/api/pagination'
import { Alert } from '@/shared/components/Alert'
import { LinkButton } from '@/shared/components/LinkButton'
import { paths } from '@/shared/config/paths'
import { PageHeader } from '@/shared/components/PageHeader'
import { Pagination } from '@/shared/components/Pagination'
import { Spinner } from '@/shared/components/Spinner'
import { useDebouncedValue } from '@/shared/hooks/useDebouncedValue'
import { MonitorFilterBar } from '../components/MonitorFilterBar'
import { MonitorTable } from '../components/MonitorTable'
import { parseMonitorStatus } from '../constants'
import { useMonitors } from '../queries'
import styles from './MonitorListPage.module.css'

export function MonitorListPage() {
  const { user } = useAuth()
  const credits = useCreditSummary()
  // Filters live in the URL, so a filtered page can be reloaded or shared as a link.
  const [searchParams, setSearchParams] = useSearchParams()
  const search = searchParams.get('search') ?? ''
  const debouncedSearch = useDebouncedValue(search.trim())
  const status = parseMonitorStatus(searchParams.get('status'))
  const page = parsePageNumber(searchParams.get('page'))

  const { data, isPending, isError, error, isFetching } = useMonitors({
    status,
    search: debouncedSearch || undefined,
    page,
  })

  function setFilter(name: 'status' | 'search', value: string | undefined) {
    // replace: typing in the search box must not add one browser history entry per key
    setSearchParams(
      (params) => {
        if (value) params.set(name, value)
        else params.delete(name)
        params.delete('page') // a new filter starts again from the first page
        return params
      },
      { replace: true },
    )
  }

  function handlePageChange(next: number) {
    setSearchParams((params) => {
      if (next > 1) params.set('page', String(next))
      else params.delete('page')
      return params
    })
  }

  // Plan usage is meaningful only for the full, unfiltered list.
  const plan = user?.plan
  const usage =
    plan && data && !status && !debouncedSearch
      ? `${data.count} din ${plan.max_monitors} monitoare · plan ${plan.name}`
      : plan && `Plan ${plan.name}`

  return (
    <>
      <PageHeader
        title="Monitoarele mele"
        description={usage}
        actions={<LinkButton to={paths.newMonitor}>Adaugă monitor</LinkButton>}
      />

      {credits.data && (
        <div className={styles.credits}>
          <CreditBalance summary={credits.data} hasBuyLink />
        </div>
      )}

      <MonitorFilterBar
        status={status}
        search={search}
        onStatusChange={(next) => setFilter('status', next)}
        onSearchChange={(next) => setFilter('search', next)}
      />

      {isPending ? (
        <Spinner />
      ) : isError ? (
        <Alert>{getErrorMessage(error)}</Alert>
      ) : data.count === 0 ? (
        <Alert tone="info">Nu ai niciun monitor care să corespundă filtrelor.</Alert>
      ) : (
        <div aria-busy={isFetching}>
          <MonitorTable monitors={data.results} />
          <Pagination
            page={data.page}
            pageCount={data.num_pages}
            total={data.count}
            onPageChange={handlePageChange}
          />
        </div>
      )}
    </>
  )
}
