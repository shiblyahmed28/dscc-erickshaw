import type { Page } from '@playwright/test'

// X17: what a printed card draws, read from the PDF itself (card-photo and approvals specs).

/** Width and height of every image XObject in the PDF (their dictionaries are not compressed). */
function imageSizes(pdf: string): Array<[number, number]> {
  const sizes: Array<[number, number]> = []
  for (const dict of pdf.match(/<<[^<>]*\/Subtype\s*\/Image[^<>]*>>/g) ?? []) {
    const w = /\/Width\s+(\d+)/.exec(dict)
    const h = /\/Height\s+(\d+)/.exec(dict)
    if (w && h) sizes.push([Number(w[1]), Number(h[1])])
  }
  return sizes
}

/** The bytes of a PDF as text, one character for each byte. */
export function pdfText(page: Page, url: string): Promise<string> {
  return page.evaluate(async (u) => {
    const res = await fetch(u)
    const buffer = new Uint8Array(await res.arrayBuffer())
    let text = ''
    for (const b of buffer) text += String.fromCharCode(b)
    return text
  }, url)
}

/** How many images have the proportions of a passport photo. */
export function portraitImages(pdf: string): number {
  return imageSizes(pdf).filter(([w, h]) => w / h > 0.7 && w / h < 0.9).length
}
