import { useState, type FormEvent } from 'react'
import { toFormErrors } from '@/shared/api/errorMessages'
import { Alert } from '@/shared/components/Alert'
import { Button } from '@/shared/components/Button'
import { SelectField, TextField } from '@/shared/components/FormField'
import {
  ALERT_CHANNEL_TYPE_LABELS,
  ALERT_CHANNEL_TYPES,
  TARGET_HINTS,
  TARGET_LABELS,
  TARGET_PLACEHOLDERS,
} from '../constants'
import type { AlertChannelInput, AlertChannelType } from '../types'
import styles from './AlertChannelForm.module.css'

const EMPTY_CHANNEL: AlertChannelInput = { name: '', channel_type: 'email', target: '' }
const FORM_FIELDS = Object.keys(EMPTY_CHANNEL)

interface AlertChannelFormProps {
  /** False on plans without webhook alerts: only email can be picked. */
  canUseWebhooks: boolean
  error?: unknown
  isSubmitting: boolean
  onSubmit: (input: AlertChannelInput, reset: () => void) => void
}

/** Adds a channel; the help text under the address field changes with the type. */
export function AlertChannelForm({
  canUseWebhooks,
  error,
  isSubmitting,
  onSubmit,
}: AlertChannelFormProps) {
  const [values, setValues] = useState(EMPTY_CHANNEL)
  const { fieldErrors, formError } = toFormErrors(error, FORM_FIELDS)
  const typeOptions = ALERT_CHANNEL_TYPES.map((type) => {
    const isLocked = type !== 'email' && !canUseWebhooks
    const label = ALERT_CHANNEL_TYPE_LABELS[type]
    return { value: type, label: isLocked ? `${label} (planul Pro)` : label, disabled: isLocked }
  })

  function update<K extends keyof AlertChannelInput>(field: K, value: AlertChannelInput[K]) {
    setValues((current) => ({ ...current, [field]: value }))
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    onSubmit(values, () => setValues(EMPTY_CHANNEL))
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit} noValidate>
      {formError && <Alert>{formError}</Alert>}
      <div className={styles.row}>
        <TextField
          label="Nume"
          required
          placeholder="ex. Echipa de suport"
          value={values.name}
          error={fieldErrors.name}
          onChange={(event) => update('name', event.target.value)}
        />
        <SelectField
          label="Tip"
          options={typeOptions}
          value={values.channel_type}
          error={fieldErrors.channel_type}
          onChange={(event) => update('channel_type', event.target.value as AlertChannelType)}
        />
      </div>
      <TextField
        label={TARGET_LABELS[values.channel_type]}
        type={values.channel_type === 'email' ? 'email' : 'url'}
        required
        placeholder={TARGET_PLACEHOLDERS[values.channel_type]}
        hint={TARGET_HINTS[values.channel_type]}
        value={values.target}
        error={fieldErrors.target}
        onChange={(event) => update('target', event.target.value)}
      />
      <div>
        <Button type="submit" isLoading={isSubmitting}>
          Adaugă canal
        </Button>
      </div>
    </form>
  )
}
