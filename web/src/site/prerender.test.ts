import { describe, expect, it } from 'vitest'
import {
  BODY_MARK,
  HEAD_MARK,
  composeSiteHtml,
  cssAssetUrls,
  duplicateIds,
  findStylesheets,
  fontPreloadHrefs,
  preloadFontStems,
} from './prerender'

// O site.html como o Vite entrega (scripts e folha de estilo do build já no lugar).
const TEMPLATE = `<!doctype html>
<html lang="pt-BR">
  <head>
    <meta charset="UTF-8" />
    ${HEAD_MARK}
    <script type="module" crossorigin src="/assets/site-Ab12.js"></script>
    <link rel="stylesheet" crossorigin href="/assets/site-Cd34.css">
    <link rel="manifest" href="/manifest.webmanifest">
  </head>
  <body>
    ${BODY_MARK}
  </body>
</html>`

const CSS =
  "@font-face{font-family:Newsreader;src:url(/assets/newsreader-latin-400-normal-Xy9_z.woff2) format('woff2')}" +
  '@font-face{font-family:"Plus Jakarta Sans Variable";src:url("/assets/plus-jakarta-sans-latin-wght-normal-eXO_dkmS.woff2")}' +
  '@font-face{font-family:"IBM Plex Mono";src:url(/assets/ibm-plex-mono-latin-400-normal-Q1.woff2)}body{color:#26282E}'

describe('pré-renderização do site', () => {
  it('acha só as folhas de estilo do build', () => {
    expect(findStylesheets(TEMPLATE)).toEqual([
      { tag: '<link rel="stylesheet" crossorigin href="/assets/site-Cd34.css">', href: '/assets/site-Cd34.css' },
    ])
    expect(findStylesheets('<link rel="stylesheet" href="https://cdn.exemplo.com/x.css">')).toEqual([])
    expect(findStylesheets('<link rel="preload" href="/assets/x.css">')).toEqual([])
  })

  it('preload só das fontes marcadas em FONTS (Newsreader e Jakarta), na ordem, com o hash do build', () => {
    expect(preloadFontStems()).toEqual(['newsreader-latin-400-normal', 'plus-jakarta-sans-latin-wght-normal'])
    expect(fontPreloadHrefs(CSS)).toEqual([
      '/assets/newsreader-latin-400-normal-Xy9_z.woff2',
      '/assets/plus-jakarta-sans-latin-wght-normal-eXO_dkmS.woff2',
    ])
    expect(fontPreloadHrefs('body{}')).toEqual([])
  })

  it('monta a página: preloads primeiro, cabeça, corpo e o CSS embutido no lugar do link', () => {
    const html = composeSiteHtml({
      template: TEMPLATE,
      head: '<title>Oi</title>',
      body: '<main id="conteudo">$& $1 corpo</main>',
      styles: [{ tag: findStylesheets(TEMPLATE)[0].tag, css: CSS }],
      fontHrefs: fontPreloadHrefs(CSS),
    })
    expect(html).not.toContain(HEAD_MARK)
    expect(html).not.toContain(BODY_MARK)
    expect(html).not.toContain('href="/assets/site-Cd34.css"')
    expect(html).toContain(`<style>${CSS}</style>`)
    // O texto do corpo entra como está (sem os padrões especiais do String.replace).
    expect(html).toContain('<main id="conteudo">$& $1 corpo</main>')
    const preload = html.indexOf('rel="preload"')
    expect(preload).toBeGreaterThan(-1)
    expect(preload).toBeLessThan(html.indexOf('<title>'))
    expect(html).toContain(
      '<link rel="preload" href="/assets/newsreader-latin-400-normal-Xy9_z.woff2" as="font" type="font/woff2" crossorigin />',
    )
    expect(html.match(/rel="preload"/g)).toHaveLength(2)
    expect(html).toContain('<script type="module" crossorigin src="/assets/site-Ab12.js"></script>')
  })

  it('recusa modelo sem marcador (ou com marcador repetido) e CSS que fecharia a tag', () => {
    expect(() => composeSiteHtml({ template: '<html></html>', head: '', body: '' })).toThrow(/site-head/)
    expect(() => composeSiteHtml({ template: `${HEAD_MARK}${HEAD_MARK}${BODY_MARK}`, head: '', body: '' })).toThrow()
    expect(() =>
      composeSiteHtml({
        template: TEMPLATE,
        head: '',
        body: '',
        styles: [{ tag: findStylesheets(TEMPLATE)[0].tag, css: 'a{}</style><script>' }],
      }),
    ).toThrow(/style/)
  })

  it('aponta ids repetidos', () => {
    expect(duplicateIds('<a id="x"></a><b id="y"></b>')).toEqual([])
    expect(duplicateIds('<a id="x"></a><svg><linearGradient id="x"/></svg><p id="z" class="a"></p><i id="z"></i>')).toEqual([
      'x',
      'z',
    ])
  })

  it('lista os arquivos que um CSS usa', () => {
    expect(cssAssetUrls(CSS)).toEqual([
      '/assets/newsreader-latin-400-normal-Xy9_z.woff2',
      '/assets/plus-jakarta-sans-latin-wght-normal-eXO_dkmS.woff2',
      '/assets/ibm-plex-mono-latin-400-normal-Q1.woff2',
    ])
  })
})
