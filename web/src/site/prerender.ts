import { FONTS } from './brand'

/**
 * As peças puras da pré-renderização do site (docs/MIRA_SITE.md, anexo A.1.1): o plugin do build
 * (web/vite-plugin-site.ts) junta o modelo `site.html` que o Vite processou, o HTML do `render()`, o CSS do site
 * embutido e os preloads das fontes. Sem Node e sem DOM: dá para testar no Vitest. Frente PLAT.
 */

export const HEAD_MARK = '<!--site-head-->'
export const BODY_MARK = '<!--site-body-->'

export interface StylesheetLink {
  /** A tag inteira, como está no HTML. */
  readonly tag: string
  /** O endereço do arquivo ("/assets/site-Ab12.css"). */
  readonly href: string
}

const LINK_TAG = /<link\b[^>]*>/gi
const attr = (tag: string, name: string) => new RegExp(`\\s${name}\\s*=\\s*("([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i').exec(tag)
const attrValue = (tag: string, name: string) => {
  const m = attr(tag, name)
  return m ? (m[2] ?? m[3] ?? m[4] ?? '') : null
}

/** As folhas de estilo que o Vite pôs no HTML (só as do próprio build, em /assets). */
export function findStylesheets(html: string): StylesheetLink[] {
  const found: StylesheetLink[] = []
  for (const tag of html.match(LINK_TAG) ?? []) {
    const rel = (attrValue(tag, 'rel') ?? '').toLowerCase().split(/\s+/)
    const href = attrValue(tag, 'href')
    if (rel.includes('stylesheet') && href && /^\/assets\/[^?#]+\.css$/.test(href)) found.push({ tag, href })
  }
  return found
}

/** Os arquivos das fontes com preload (`FONTS[*].preload`), sem a extensão: "newsreader-latin-400-normal". */
export function preloadFontStems(): string[] {
  return Object.values(FONTS)
    .filter((font) => font.preload)
    .map((font) => font.file.replace(/\.woff2$/, ''))
}

const escapeRegExp = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/**
 * Os endereços finais (com o hash do build) das fontes com preload, achados nos `url()` do CSS do site, na ordem de
 * `FONTS`. Fonte que o CSS não usa não ganha preload (preload sem uso vira aviso no console).
 */
export function fontPreloadHrefs(css: string, stems: readonly string[] = preloadFontStems()): string[] {
  const hrefs: string[] = []
  for (const stem of stems) {
    const m = new RegExp(`/assets/${escapeRegExp(stem)}-[A-Za-z0-9_-]+\\.woff2`).exec(css)
    if (m && !hrefs.includes(m[0])) hrefs.push(m[0])
  }
  return hrefs
}

export function preloadTag(href: string): string {
  return `<link rel="preload" href="${href}" as="font" type="font/woff2" crossorigin />`
}

export interface SiteHtmlParts {
  /** O `site.html` depois do Vite (com os scripts e as folhas de estilo do build). */
  readonly template: string
  /** O que entra no lugar de `<!--site-head-->`. */
  readonly head: string
  /** O que entra no lugar de `<!--site-body-->`. */
  readonly body: string
  /** As folhas de estilo do site que viram `<style>` (a tag original e o CSS dela). */
  readonly styles?: readonly { readonly tag: string; readonly css: string }[]
  /** Fontes com preload (endereços finais). */
  readonly fontHrefs?: readonly string[]
}

function replaceOnce(html: string, mark: string, value: string, what: string): string {
  const at = html.indexOf(mark)
  if (at < 0 || html.indexOf(mark, at + mark.length) >= 0) {
    throw new Error(`site.html: o marcador ${mark} (${what}) precisa aparecer uma vez só`)
  }
  return html.slice(0, at) + value + html.slice(at + mark.length)
}

/** A página final: cabeça (preloads primeiro), corpo e o CSS do site embutido no lugar do `<link>`. */
export function composeSiteHtml({ template, head, body, styles = [], fontHrefs = [] }: SiteHtmlParts): string {
  const preloads = fontHrefs.map(preloadTag)
  let html = replaceOnce(template, HEAD_MARK, [...preloads, head].filter(Boolean).join('\n    '), 'cabeça')
  html = replaceOnce(html, BODY_MARK, body, 'corpo')
  for (const { tag, css } of styles) {
    if (/<\/style/i.test(css)) throw new Error('CSS do site com "</style": não dá para embutir')
    if (!html.includes(tag)) throw new Error(`site.html: a folha de estilo ${tag} sumiu antes de embutir`)
    html = html.replace(tag, () => `<style>${css.trim()}</style>`)
  }
  return html
}

/** Ids repetidos na página (um `id` duplicado quebra rótulos, âncoras e leitores de tela). */
export function duplicateIds(html: string): string[] {
  const seen = new Set<string>()
  const repeated = new Set<string>()
  for (const m of html.matchAll(/<[a-zA-Z][^>]*?\sid="([^"]+)"/g)) {
    const id = m[1]
    if (seen.has(id)) repeated.add(id)
    seen.add(id)
  }
  return [...repeated]
}

/** Os arquivos do build que um CSS usa (`url(/assets/…)`), para saber o que é só do site. */
export function cssAssetUrls(css: string): string[] {
  return Array.from(css.matchAll(/url\(\s*["']?(\/assets\/[^"')?#\s]+)/g), (m) => m[1])
}
