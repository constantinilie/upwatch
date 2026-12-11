import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import type { AlertChannel } from '@/features/alerts'
import { toFormErrors } from '@/shared/api/errorMessages'
import { Alert } from '@/shared/components/Alert'
import { Button } from '@/shared/components/Button'
import { SelectField, TextField } from '@/shared/components/FormField'
import { paths } from '@/shared/config/paths'
import { formatNumber } from '@/shared/lib/formatNumber'
import {
  estimateMonthlyCredits,
  HTTP_METHODS,
  MONITOR_TYPE_FEATURE,
  MONITOR_TYPE_LABELS,
  MONITOR_TYPES,
} from '../constants'
import type { HttpMethod, MonitorInput, MonitorType } from '../types'
import styles from './MonitorForm.module.css'

const METHOD_OPTIONS = HTTP_METHODS.map((method) => ({ value: method, label: method }))

const EMPTY_MONITOR: MonitorInput = {
  name: '',
  url: '',
  monitor_type: 'http',
  keyword: '',
  http_method: 'GET',
  interval_sec: 300,
}

// The inputs this form renders; API errors on any other field are shown above the form.
const FORM_FIELDS = [...Object.keys(EMPTY_MONITOR), 'alert_channel_ids']

interface MonitorFormProps {
  initialValues?: MonitorInput
  /** The minimum interval of the client's plan (shown as a hint; the API enforces the rule). */
  minIntervalSec?: number
  /** Feature codes of the client's plan; types that need a missing feature are disabled. */
  planFeatures?: readonly string[]
  /** The client's alert channels, offered as checkboxes. */
  alertChannels?: readonly AlertChannel[]
  /** The error of the last submit, if it failed. */
  error?: unknown
  isSubmitting: boolean
  submitLabel: string
  onSubmit: (input: MonitorInput) => void
  onCancel: () => void
}

/** Create / edit form for a monitor; the page decides what happens on submit. */
export function MonitorForm({
  initialValues = EMPTY_MONITOR,
  minIntervalSec,
  planFeatures = [],
  alertChannels = [],
  error,
  isSubmitting,
  submitLabel,
  onSubmit,
  onCancel,
}: MonitorFormProps) {
  const [values, setValues] = useState(initialValues)
  const { fieldErrors, formError } = toFormErrors(error, FORM_FIELDS)
  const typeOptions = MONITOR_TYPES.map((type) => {
    const feature = MONITOR_TYPE_FEATURE[type]
    const isLocked = feature !== undefined && !planFeatures.includes(feature)
    const label = MONITOR_TYPE_LABELS[type]
    return { value: type, label: isLocked ? `${label} (plan superior)` : label, disabled: isLocked }
  })
  const monthlyCredits = estimateMonthlyCredits(values.monitor_type, values.interval_sec)
  // Until the client changes the selection, a new monitor uses every channel (the API default).
  const selectedChannelIds = values.alert_channel_ids ?? alertChannels.map((channel) => channel.id)

  function update<K extends keyof MonitorInput>(field: K, value: MonitorInput[K]) {
    setValues((current) => ({ ...current, [field]: value }))
  }

  function toggleChannel(id: number, isChecked: boolean) {
    const others = selectedChannelIds.filter((channelId) => channelId !== id)
    update('alert_channel_ids', isChecked ? [...others, id] : others)
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSubmit(values)
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit} noValidate>
      {formError && <Alert>{formError}</Alert>}

      <TextField
        label="Nume"
        required
        value={values.name}
        error={fieldErrors.name}
        onChange={(event) => update('name', event.target.value)}
      />
      <TextField
        label="URL"
        type="url"
        required
        placeholder="https://exemplu.ro"
        value={values.url}
        error={fieldErrors.url}
        onChange={(event) => update('url', event.target.value)}
      />

      <div className={styles.row}>
        <SelectField
          label="Tip monitor"
          options={typeOptions}
          value={values.monitor_type}
          error={fieldErrors.monitor_type}
          onChange={(event) => update('monitor_type', event.target.value as MonitorType)}
        />
        <SelectField
          label="Metodă HTTP"
          options={METHOD_OPTIONS}
          value={values.http_method}
          error={fieldErrors.http_method}
          onChange={(event) => update('http_method', event.target.value as HttpMethod)}
        />
      </div>

      {values.monitor_type === 'keyword' && (
        <TextField
          label="Keyword"
          required
          hint="Textul care trebuie să apară în pagină."
          value={values.keyword}
          error={fieldErrors.keyword}
          onChange={(event) => update('keyword', event.target.value)}
        />
      )}

      <TextField
        label="Interval verificare (secunde)"
        type="number"
        min={minIntervalSec}
        hint={[
          minIntervalSec && `Planul tău permite minim ${minIntervalSec} de secunde.`,
          `Cost estimat: cca. ${formatNumber(monthlyCredits)} credite pe lună.`,
        ]
          .filter(Boolean)
          .join(' ')}
        value={values.interval_sec}
        error={fieldErrors.interval_sec}
        onChange={(event) => update('interval_sec', event.target.valueAsNumber)}
      />

      <fieldset className={styles.channels} aria-describedby="alert-channels-hint">
        <legend className={styles.legend}>Alerte trimise pe</legend>
        {alertChannels.length === 0 ? (
          <p id="alert-channels-hint" className={styles.hint}>
            Nu ai canale de alertă. <Link to={paths.alerts}>Adaugă unul</Link> ca să afli când
            site-ul cade.
          </p>
        ) : (
          <>
            {alertChannels.map((channel) => (
              <label key={channel.id} className={styles.checkbox}>
                <input
                  type="checkbox"
                  checked={selectedChannelIds.includes(channel.id)}
                  onChange={(event) => toggleChannel(channel.id, event.target.checked)}
                />
                {channel.name} ({channel.channel_type_label})
              </label>
            ))}
            <p id="alert-channels-hint" className={styles.hint}>
              Fără niciun canal bifat nu primești alerte pentru acest monitor.
            </p>
          </>
        )}
        {fieldErrors.alert_channel_ids && (
          <p className={styles.error} role="alert">
            {fieldErrors.alert_channel_ids}
          </p>
        )}
      </fieldset>

      <div className={styles.actions}>
        <Button type="submit" isLoading={isSubmitting}>
          {submitLabel}
        </Button>
        <Button variant="secondary" onClick={onCancel} disabled={isSubmitting}>
          Renunță
        </Button>
      </div>
    </form>
  )
}
