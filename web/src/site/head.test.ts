import { describe, expect, it } from 'vitest'
import { BRAND, fill } from './brand'
import type { Brand } from './brand'
import plans from './data/plans.json'
import { escapeHtml, headHtml, jsonLd, robotsWithSitemap, scriptJson, siteUrl, sitemapXml } from './head'

const withDomain: Brand = { ...BRAND, siteUrl: 'https://exemplo.com.br' }

/** O JSON-LD que está dentro do `<head>`. */
function ldFrom(head: string): Record<string, unknown> {
  const m = /<script type="application\/ld\+json">([\s\S]*?)<\/script>/.exec(head)
  expect(m).not.toBeNull()
  return JSON.parse(m?.[1] ?? '{}') as Record<string, unknown>
}

describe('head do site (seção 14)', () => {
  it('título e descrição saem de BRAND, sem canonical nem og:url enquanto não há domínio', () => {
    const head = headHtml()
    expect(head).toContain(`<title>${escapeHtml(fill('{nome} · a IA que aprende a sua empresa'))}</title>`)
    expect(head).toContain(`<meta name="description" content="${escapeHtml(fill(BRAND.description))}" />`)
    expect(head).toContain('<meta property="og:locale" content="pt_BR" />')
    expect(head).toContain('<meta name="twitter:card" content="summary" />')
    expect(head).toContain('<meta name="theme-color" content="#E8E7E1" />')
    expect(head).not.toContain('rel="canonical"')
    expect(head).not.toContain('og:url')
    expect(head).not.toContain('og:image')
  })

  it('com o domínio: canonical e og:url com a barra no fim', () => {
    const head = headHtml(withDomain)
    expect(head).toContain('<link rel="canonical" href="https://exemplo.com.br/" />')
    expect(head).toContain('<meta property="og:url" content="https://exemplo.com.br/" />')
    expect(ldFrom(head).url).toBe('https://exemplo.com.br/')
  })

  it('troca de nome muda tudo junto (inclusive com nome masculino)', () => {
    const liro: Brand = { ...BRAND, name: 'Liro', article: 'o', pronoun: 'ele' }
    const head = headHtml(liro)
    expect(head).toContain('<title>Liro · a IA que aprende a sua empresa</title>')
    expect(head).toContain('o Liro anota')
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
