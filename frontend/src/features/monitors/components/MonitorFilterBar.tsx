import { SelectField, TextField } from '@/shared/components/FormField'
import {
  MONITOR_SORT_LABELS,
  MONITOR_SORTS,
  MONITOR_STATUS_LABELS,
  MONITOR_STATUSES,
  parseMonitorSort,
  parseMonitorStatus,
} from '../constants'
import type { MonitorSort, MonitorStatus } from '../types'
import styles from './MonitorFilterBar.module.css'

const STATUS_OPTIONS = [
  { value: '', label: 'Toate' },
  ...MONITOR_STATUSES.map((status) => ({ value: status, label: MONITOR_STATUS_LABELS[status] })),
]
const SORT_OPTIONS = MONITOR_SORTS.map((sort) => ({
  value: sort,
  label: MONITOR_SORT_LABELS[sort],
}))

interface MonitorFilterBarProps {
  status: MonitorStatus | undefined
  search: string
  sort: MonitorSort
  onStatusChange: (status: MonitorStatus | undefined) => void
  onSearchChange: (search: string) => void
  onSortChange: (sort: MonitorSort) => void
}

/** Search, status filter and sort above the monitor dashboard; the page owns the values. */
export function MonitorFilterBar({
  status,
  search,
  sort,
  onStatusChange,
  onSearchChange,
  onSortChange,
}: MonitorFilterBarProps) {
  return (
    <div className={styles.bar}>
      <TextField
        label="Caută"
        type="search"
        placeholder="Nume sau URL"
        value={search}
        onChange={(event) => onSearchChange(event.target.value)}
      />
      <SelectField
        label="Status"
        options={STATUS_OPTIONS}
        value={status ?? ''}
        onChange={(event) => onStatusChange(parseMonitorStatus(event.target.value))}
      />
      <SelectField
        label="Sortează după"
        options={SORT_OPTIONS}
        value={sort}
        onChange={(event) => onSortChange(parseMonitorSort(event.target.value) ?? 'name')}
      />
    </div>
  )
}
