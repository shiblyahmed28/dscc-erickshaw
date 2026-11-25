import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useAuth } from 'react-oidc-context'
import { Button } from '@/shared/components/ui/button'
import { PageHeader } from '@/shared/components/PageHeader'
import { loginExtraParams } from '@/shared/auth/oidcConfig'
import { useLang } from '@/shared/i18n/useLang'

/** Public landing page: Sign in (mobile or email + password via Keycloak), Register, Forgot password. */
export default function LandingPage() {
  const { t } = useTranslation('auth')
  const auth = useAuth()
  const lang = useLang()
  const navigate = useNavigate()

  useEffect(() => {
    if (auth.isAuthenticated) void navigate('/home', { replace: true })
  }, [auth.isAuthenticated, navigate])

  return (
    <div className="grid gap-5">
      <PageHeader title={t('landing.title')} subtitle={t('landing.intro')} />
      <div className="grid gap-4 sm:grid-cols-2">
        <section className="grid content-start gap-3 rounded-xl border border-line bg-surface p-5">
          <p className="m-0 text-muted">{t('landing.signInHint')}</p>
          <div>
            <Button
              size="lg"
              className="min-h-11"
              onClick={() => void auth.signinRedirect({ extraQueryParams: loginExtraParams(lang) })}
            >
              {t('signIn')}
            </Button>
          </div>
          <p className="m-0 text-sm">
            <Link to="/forgot-password">{t('forgot.link')}</Link>
          </p>
        </section>
        <section className="grid content-start gap-3 rounded-xl border border-line bg-surface p-5">
          <p className="m-0 text-muted">{t('landing.registerHint')}</p>
          <div>
            <Button asChild variant="outline" size="lg" className="min-h-11">
              <Link to="/register">{t('registerCta')}</Link>
            </Button>
          </div>
        </section>
      </div>
    </div>
  )
}
