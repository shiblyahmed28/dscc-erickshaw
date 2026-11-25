import { useTranslation } from 'react-i18next'
import { Logo } from './Logo'
import { OrgBrand } from './OrgBrand'

/** The DSCC emblem with the organisation and system name. */
export function Brand() {
  const { t } = useTranslation('common')
  return (
    <>
      <div className="flex items-center gap-2.5 px-2 pb-[18px]">
        <Logo />
        <div>
          <div className="leading-tight font-bold">{t('app.org')}</div>
          <div className="text-[12.5px] opacity-80">{t('app.system')}</div>
        </div>
      </div>
      <OrgBrand />
    </>
  )
}
