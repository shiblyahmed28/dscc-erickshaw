import '@testing-library/jest-dom/vitest'
import { afterEach, beforeEach } from 'vitest'
import { cleanup, configure } from '@testing-library/react'
import i18n, { initI18n } from '@/shared/i18n'

initI18n('bn')

// Testing Library waits 1 s for `findBy*` by default. The suite runs one file per CPU thread
// (vitest.config.ts), so the jsdom setup of eight files at once can push a query past that and
// fail a test that is actually fine. Waiting longer makes the async queries survive the load;
// it never hides a real failure, because a broken element still never appears.
configure({ asyncUtilTimeout: 5_000 })

beforeEach(async () => {
  window.localStorage.clear()
  document.documentElement.removeAttribute('data-skin')
  await i18n.changeLanguage('bn')
})

afterEach(() => cleanup())
