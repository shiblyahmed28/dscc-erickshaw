import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'

/** Sets <title> as "<page> · <system>" in the current language. */
export function useDocumentTitle(page?: string) {
  const { t, i18n } = useTranslation('common')
  useEffect(() => {
    const system = t('app.system')
    document.title = page ? `${page} · ${system}` : system
  }, [page, t, i18n.language])
}
