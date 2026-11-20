import '@testing-library/jest-dom/vitest'
import { afterEach, beforeEach } from 'vitest'
import { cleanup } from '@testing-library/react'
import i18n, { initI18n } from '@/shared/i18n'

initI18n('bn')

beforeEach(async () => {
  window.localStorage.clear()
  document.documentElement.removeAttribute('data-skin')
  await i18n.changeLanguage('bn')
})

afterEach(() => cleanup())
