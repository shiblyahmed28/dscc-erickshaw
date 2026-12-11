import { useTranslation } from 'react-i18next'
import { toast } from 'sonner'
import { Button } from '@/shared/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/shared/components/ui/dialog'
import { LoadingState } from '@/shared/components/LoadingState'
import { StatusChip } from '@/shared/components/StatusChip'
import { useApiError } from '@/shared/api/useApiError'
import { formatDateTime, formatNumber } from '@/shared/i18n/format'
import { useLang } from '@/shared/i18n/useLang'
import type { UiStyle } from '@/shared/style/styles'
import { useSaveTheme, useThemeHistory } from '../api/appearanceApi'
import type { TokenValues } from '../types'

/** Every published version of a style, newest first; "restore" copies one into the draft. */
export function HistoryDialog({
  style,
  open,
  onClose,
  onRestored,
}: {
  style: UiStyle
  open: boolean
  onClose: () => void
  onRestored: (tokens: TokenValues, version: number | null) => void
}) {
  const { t } = useTranslation('settings')
  const lang = useLang()
  const apiError = useApiError()
  const history = useThemeHistory(style, open)
  const { restore } = useSaveTheme(style)
  return (
    <Dialog open={open} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t('appearance.history.title')}</DialogTitle>
          <DialogDescription>{t(`appearance.style.${style}`)}</DialogDescription>
        </DialogHeader>
        {history.isLoading ? <LoadingState /> : null}
        {history.data && history.data.versions.length === 0 ? (
          <p className="m-0 text-sm text-muted">{t('appearance.history.none')}</p>
        ) : null}
        <ul className="m-0 grid list-none gap-2 p-0">
          {(history.data?.versions ?? []).map((v) => (
            <li
              key={v.id}
              className="flex items-center justify-between gap-3 rounded-md border border-line p-2 text-sm"
            >
              <span className="grid">
                <strong>
                  {t('appearance.history.version', { n: formatNumber(v.version ?? 0, lang) })}{' '}
                  <StatusChip variant={v.status === 'PUBLISHED' ? 'good' : 'neutral'}>
                    {t(`appearance.history.${v.status}`)}
                  </StatusChip>
                </strong>
                <span className="text-muted">
                  {v.published_at ? formatDateTime(v.published_at, lang) : ''}
                  {v.published_by ? ` · ${v.published_by}` : ''}
                </span>
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={restore.isPending}
                onClick={() =>
                  restore.mutate(v.version ?? 0, {
                    onSuccess: (draft) => {
                      onRestored(draft.tokens, draft.based_on_version)
                      toast.success(t('appearance.history.restored'))
                      onClose()
                    },
                    onError: (e) => toast.error(apiError(e)),
                  })
                }
              >
                {t('appearance.history.restore')}
              </Button>
            </li>
          ))}
        </ul>
      </DialogContent>
    </Dialog>
  )
}
