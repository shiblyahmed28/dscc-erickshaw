import { expect, test, type Page } from '@playwright/test'

// X12.7: the print stylesheets of City File and Path. On A4 width, in print media, the working
// chrome (bars, rail, tabs) is gone, the page is black on white and does not scroll sideways.
// Classic prints by its own rules (tokens.css) and is checked the same way.

const A4_WIDTH = 794 // 210 mm at 96 dpi

interface PrintState {
  overflow: number
  background: string
  shell: string
}

/** Measured in the browser; a string, because the specs are compiled without the DOM library. */
const MEASURE = `(() => {
  const doc = document.documentElement
  const shell = document.querySelector('[data-shell]')
  return {
    overflow: doc.scrollWidth - doc.clientWidth,
    background: getComputedStyle(document.body).backgroundColor,
    shell: shell ? getComputedStyle(shell).display : 'none',
  }
})()`

async function measure(page: Page): Promise<PrintState> {
  return page.evaluate<PrintState>(MEASURE)
}

const WHITE = ['rgb(255, 255, 255)', 'rgba(0, 0, 0, 0)']

for (const ui of ['classic', 'nothi', 'poth'] as const) {
  test(`the register and an application print cleanly (${ui})`, async ({ page }) => {
    test.setTimeout(120_000)
    await page.setViewportSize({ width: A4_WIDTH, height: 1123 })
    await page.goto(`/officer/applications?ui=${ui}`)
    const first = page.getByRole('table').first().getByRole('link').first()
    await expect(first).toBeVisible({ timeout: 30_000 })
    await page.emulateMedia({ media: 'print' })
    let state = await measure(page)
    expect(state.overflow, `register in ${ui}`).toBeLessThanOrEqual(1)
    expect(WHITE).toContain(state.background)
    expect(state.shell).toBe('none')

    await page.emulateMedia({ media: 'screen' })
    await first.click()
    await expect(page).toHaveURL(/\/officer\/applications\/[0-9a-f-]{36}/)
    await expect(page.getByRole('heading', { level: 2 }).first()).toBeVisible({ timeout: 30_000 })
    await page.emulateMedia({ media: 'print' })
    state = await measure(page)
    expect(state.overflow, `application in ${ui}`).toBeLessThanOrEqual(1)
    expect(WHITE).toContain(state.background)
    expect(state.shell).toBe('none')
    // the folder tabs are for the screen: the page shows its content, not a row of tabs
    await expect(page.getByRole('tablist')).toBeHidden()
  })
}
