import { useTranslation } from 'react-i18next'

/** The name of a dialog's X button for a screen reader, in the reader's language. */
export function CloseText() {
  const { t } = useTranslation()
  return <>{t('common:action.closeDialog')}</>
}
