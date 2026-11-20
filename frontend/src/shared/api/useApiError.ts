import { useCallback } from 'react'
import { useTranslation } from 'react-i18next'
import { isApiError } from './errors'

/** Returns a function turning any thrown value into a message in the current language. */
export function useApiError(): (error: unknown) => string {
  const { t, i18n } = useTranslation('errors')
  return useCallback(
    (error: unknown) => {
      if (isApiError(error)) {
        const picked = i18n.language === 'en' ? error.messageEn : error.messageBn
        if (picked) return picked
        if (error.code === 'TIMEOUT') return t('timeout')
        if (error.type === 'network') return t('network')
        return error.messageEn || t('generic.title')
      }
      return t('generic.title')
    },
    [t, i18n.language],
  )
}
