import { useTranslation } from 'react-i18next'

/** Emblem placeholder + organisation and system name (official logo only when DSCC supplies it). */
export function Brand() {
  const { t } = useTranslation('common')
  return (
    <div className="flex items-center gap-2.5 px-2 pb-[18px]">
      <div
        aria-hidden
        className="grid size-[42px] flex-none place-items-center rounded-full bg-white shadow-[inset_0_0_0_3px_var(--accent)]"
      >
        <b className="text-xs tracking-wide text-[#006a4e]">{t('app.emblem')}</b>
      </div>
      <div>
        <div className="leading-tight font-bold">{t('app.org')}</div>
        <div className="text-[12.5px] opacity-80">{t('app.system')}</div>
      </div>
    </div>
  )
}
