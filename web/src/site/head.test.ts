import { describe, expect, it } from 'vitest'
import { BRAND, brandFor, fill } from './brand'
import type { Brand } from './brand'
import plans from './data/plans.json'
import { VITRINE_ROBOTS, escapeHtml, headHtml, jsonLd, robotsWithSitemap, scriptJson, siteUrl, sitemapXml } from './head'

const withDomain: Brand = { ...BRAND, siteUrl: 'https://exemplo.com.br' }

/** O JSON-LD que está dentro do `<head>`. */
function ldFrom(head: string): Record<string, unknown> {
  const m = /<script type="application\/ld\+json">([\s\S]*?)<\/script>/.exec(head)
  expect(m).not.toBeNull()
  return JSON.parse(m?.[1] ?? '{}') as Record<string, unknown>
}

describe('head do site (spec v2, 6.3)', () => {
  it('título e descrição saem de BRAND, sem canonical nem og:url enquanto não há domínio', () => {
    const head = headHtml()
    expect(head).toContain(`<title>${escapeHtml('Luvela · a IA no centro da sua empresa')}</title>`)
    expect(head).toContain(`<meta name="description" content="${escapeHtml(fill(BRAND.description))}" />`)
    expect(head).toContain('<meta property="og:locale" content="pt_BR" />')
    expect(head).toContain('<meta name="twitter:card" content="summary" />')
    expect(head).toContain('<meta name="theme-color" content="#0B1530" />')
    expect(head).not.toContain('rel="canonical"')
    expect(head).not.toContain('og:url')
    expect(head).not.toContain('og:image')
  })

  it('com o domínio: canonical e og:url com a barra no fim', () => {
    const head = headHtml(withDomain)
    expect(head).toContain('<link rel="canonical" href="https://exemplo.com.br/" />')
    expect(head).toContain('<meta property="og:url" content="https://exemplo.com.br/" />')
    expect(ldFrom(head).url).toBe('https://exemplo.com.br/')
    // Com endereço, a imagem das redes entra com largura, altura e descrição.
    expect(head).toContain('<meta property="og:image" content="https://exemplo.com.br/og-image.png" />')
    expect(head).toContain('<meta property="og:image:width" content="1200" />')
    expect(head).toContain('<meta property="og:image:height" content="630" />')
    expect(head).toContain('<meta property="og:image:alt" content="O logo da Luvela, uma lua deitada que segura uma luz acesa')
    expect(head).toContain('<meta name="twitter:card" content="summary_large_image" />')
  })

  it('vitrine: o endereço público, a descrição sem "Comece grátis." e o robots próprio', () => {
    const head = headHtml(brandFor('vitrine'))
    expect(head).toContain('<link rel="canonical" href="https://luvela.com.br/" />')
    expect(head).toContain('<meta property="og:url" content="https://luvela.com.br/" />')
    expect(head).toContain('<meta property="og:image" content="https://luvela.com.br/og-image.png" />')
    expect(head).toContain('content="A Luvela atende seus clientes, organiza a agenda, cobra no Pix e te avisa do que importa. Uma IA que pede o seu ok."')
    expect(head).not.toContain('Comece grátis')
    expect(robotsWithSitemap(VITRINE_ROBOTS, 'https://luvela.com.br/')).toBe('User-agent: *\nAllow: /\nSitemap: https://luvela.com.br/sitemap.xml\n')
    expect(sitemapXml('https://luvela.com.br/', '2026-11-12')).toContain('<loc>https://luvela.com.br/</loc>')
  })

  it('troca de nome muda tudo junto (inclusive com nome masculino)', () => {
    const liro: Brand = { ...BRAND, name: 'Liro', article: 'o', pronoun: 'ele' }
    const head = headHtml(liro)
    expect(head).toContain('<title>Liro · a IA no centro da sua empresa</title>')
    expect(head).toContain('O Liro atende seus clientes')
    expect(head).toContain('content="Liro"')
    expect(head).not.toMatch(new RegExp(`\\b${BRAND.name}\\b`))
  })

  it('JSON-LD SoftwareApplication com as ofertas do plans.json, sem nota nem avaliação', () => {
    const data = jsonLd()
    expect(data['@type']).toBe('SoftwareApplication')
    expect(data.applicationCategory).toBe('BusinessApplication')
    expect(data.operatingSystem).toBe('Web')
    expect(data.name).toBe(BRAND.name)
    const offers = data.offers as { price: number; priceCurrency: string; name: string }[]
    expect(offers.map((o) => o.price)).toEqual(plans.plans.map((p) => p.monthlyCents / 100))
    expect(offers.map((o) => o.price)).toEqual([0, 97, 197])
    expect(new Set(offers.map((o) => o.priceCurrency))).toEqual(new Set(['BRL']))
    const text = JSON.stringify(data)
    expect(text).not.toMatch(/aggregateRating|review|ratingValue/i)
    expect(ldFrom(headHtml())).toEqual(JSON.parse(JSON.stringify(data)))
  })

  it('o bloco de dados nunca fecha a tag do script', () => {
    const out = scriptJson({ x: '</script><script>alert(1)</script><!--' })
    expect(out).not.toContain('</script')
    expect(out).not.toContain('<!--')
    expect(JSON.parse(out)).toEqual({ x: '</script><script>alert(1)</script><!--' })
  })

  it('endereço do site: só http(s), normalizado', () => {
    expect(siteUrl()).toBeNull()
    expect(siteUrl({ ...BRAND, siteUrl: 'https://exemplo.com.br/sobre?x=1#y' })).toBe('https://exemplo.com.br/sobre/')
    expect(() => siteUrl({ ...BRAND, siteUrl: 'javascript:alert(1)' })).toThrow()
    expect(() => siteUrl({ ...BRAND, siteUrl: 'não é url' })).toThrow()
  })

  it('mapa do site e robots.txt (só com o domínio)', () => {
    const xml = sitemapXml('https://exemplo.com.br/', '2026-11-09')
    expect(xml).toContain('<loc>https://exemplo.com.br/</loc>')
    expect(xml).toContain('<lastmod>2026-11-09</lastmod>')
    expect(() => sitemapXml('https://exemplo.com.br/', '9/11/2026')).toThrow()
    const robots = 'User-agent: *\nAllow: /\nDisallow: /api/\n'
    const once = robotsWithSitemap(robots, 'https://exemplo.com.br/')
    expect(once).toBe(`${robots}Sitemap: https://exemplo.com.br/sitemap.xml\n`)
    expect(robotsWithSitemap(once, 'https://exemplo.com.br/')).toBe(once)
  })
})
