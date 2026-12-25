import { useLang } from '@/shared/i18n/useLang'
import { useMatrix } from '../api/notifyApi'

/** The names of events and recipients in the language of the page (the server's own, from the
 * matrix); the code itself while they load or when the server knows no name. */
export function useNotifyNames() {
  const lang = useLang()
  const matrix = useMatrix().data
  return {
    event: (code: string) => {
      const e = matrix?.events.find((x) => x.code === code)
      return (lang === 'bn' ? e?.name_bn : e?.name_en) || code
    },
    audience: (code: string) =>
      matrix?.columns.find((c) => c.audience === code)?.label[lang] || code,
  }
}
