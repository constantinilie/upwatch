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
import { MonitorCard } from '../components/MonitorCard'
import { parseMonitorSort, parseMonitorStatus } from '../constants'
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
  const sort = parseMonitorSort(searchParams.get('sort')) ?? 'name'
  const page = parsePageNumber(searchParams.get('page'))

  const { data, isPending, isError, error, isFetching } = useMonitors({
    status,
    search: debouncedSearch || undefined,
    sort,
    page,
  })

  function setFilter(name: 'status' | 'search' | 'sort', value: string | undefined) {
    // replace: typing in the search box must not add one browser history entry per key
    setSearchParams(
      (params) => {
        // name is the default sort, so it is left out of the URL
        if (value && !(name === 'sort' && value === 'name')) params.set(name, value)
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
        sort={sort}
        onStatusChange={(next) => setFilter('status', next)}
        onSearchChange={(next) => setFilter('search', next)}
        onSortChange={(next) => setFilter('sort', next)}
      />

      {isPending ? (
        <Spinner />
      ) : isError ? (
        <Alert>{getErrorMessage(error)}</Alert>
      ) : data.count === 0 ? (
        <Alert tone="info">Nu ai niciun monitor care să corespundă filtrelor.</Alert>
      ) : (
        <div aria-busy={isFetching}>
          <div className={styles.grid}>
            {data.results.map((monitor) => (
              <MonitorCard key={monitor.id} monitor={monitor} />
            ))}
          </div>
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
