import { Alert } from '@/shared/components/Alert'
import { LinkButton } from '@/shared/components/LinkButton'
import { paths } from '@/shared/config/paths'

interface MonitorLoadErrorProps {
  message: string
}

/** Shown instead of a monitor page when the monitor cannot be loaded, with a way back to the list. */
export function MonitorLoadError({ message }: MonitorLoadErrorProps) {
  return (
    <>
      <Alert>{message}</Alert>
      <p>
        <LinkButton to={paths.monitors} variant="secondary">
          Înapoi la monitoare
        </LinkButton>
      </p>
    </>
  )
}
