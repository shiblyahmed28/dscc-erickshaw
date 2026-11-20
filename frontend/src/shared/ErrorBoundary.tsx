import { Component, type ErrorInfo, type ReactNode } from 'react'
import { withTranslation, type WithTranslation } from 'react-i18next'
import { isApiError } from '@/shared/api/errors'
import { ErrorState } from '@/shared/components/ErrorState'

interface State {
  error: unknown
}

/** Per-app boundary: friendly bilingual message plus the request ID when the error carries one. */
class Boundary extends Component<WithTranslation & { children: ReactNode }, State> {
  override state: State = { error: null }

  static getDerivedStateFromError(error: unknown): State {
    return { error }
  }

  override componentDidCatch(error: unknown, info: ErrorInfo) {
    console.error('UI error', error, info.componentStack)
  }

  override render() {
    const { error } = this.state
    if (error === null) return this.props.children
    const { t } = this.props
    return (
      <div className="mx-auto max-w-xl p-6">
        <ErrorState
          title={t('errors:generic.title')}
          message={t('errors:generic.body')}
          requestId={isApiError(error) ? error.requestId : undefined}
          onRetry={() => window.location.reload()}
        />
      </div>
    )
  }
}

export const ErrorBoundary = withTranslation(['errors', 'common'])(Boundary)
