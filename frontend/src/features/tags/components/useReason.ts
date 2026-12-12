import { useTranslation } from 'react-i18next'

/** An officer reads the reason of a failure; the codes the page does not know are shown as they are. */
export function useReason() {
  const { t } = useTranslation('tags')
  return (code: string) => (code ? t(`reason.${code}`, { defaultValue: code }) : '')
}
