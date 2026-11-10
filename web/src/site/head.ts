import { BRAND, COLORS, fill } from './brand'
import type { Brand } from './brand'
import plansData from './data/plans.json'

/**
 * O `<head>` da página (docs/MIRA_SITE.md, seção 14): título, descrição, Open Graph, o JSON-LD e, quando o domínio
 * existir, o canonical e o mapa do site. Tudo com o nome de `BRAND`. Frente PLAT.
 *
 * Sem data, sorteio ou ambiente no que sai daqui: o HTML do build é sempre o mesmo para o mesmo código.
 */

export const SITE_TITLE = '{nome} · a IA que aprende a sua empresa'

/**
 * A imagem das redes (1200 × 630, em `public/`), que ainda não existe: sai do SVG do robô quando houver domínio
 * (seção 15, item 6). Só entra no HTML com o domínio e com este caminho preenchidos.
 */
export const OG_IMAGE: { path: string; width: number; height: number; alt: string } | null = null

/** O que o JSON-LD lê de `plans.json` (gerado de plans.py pelo scripts/site_metrics.py). */
interface PlansLike {
  readonly currency: string
  readonly plans: readonly { readonly name: string; readonly monthlyCents: number }[]
}

/**
 * O endereço público do site, normalizado com a barra no fim ("https://exemplo.com.br/"), ou nulo enquanto o domínio
 * não existe. Endereço que não é http(s) é erro de configuração (o build para).
 */
export function siteUrl(brand: Brand = BRAND): string | null {
  if (!brand.siteUrl) return null
  let url: URL
  try {
    url = new URL(brand.siteUrl)
  } catch {
    throw new Error(`BRAND.siteUrl inválido: ${brand.siteUrl}`)
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') throw new Error(`BRAND.siteUrl precisa ser http(s): ${brand.siteUrl}`)
  url.hash = ''
  url.search = ''
  if (!url.pathname.endsWith('/')) url.pathname += '/'
  return url.href
}

/** O JSON-LD `SoftwareApplication`: ofertas em reais vindas de `plans.json`; sem nota, avaliação ou cliente. */
export function jsonLd(brand: Brand = BRAND, catalog: PlansLike = plansData): Record<string, unknown> {
  const url = siteUrl(brand)
  return {
    '@context': 'https://schema.org',
    '@type': 'SoftwareApplication',
    name: brand.name,
    description: fill(brand.description, brand),
    applicationCategory: 'BusinessApplication',
    operatingSystem: 'Web',
    inLanguage: brand.locale,
    ...(url ? { url } : {}),
    offers: catalog.plans.map((plan) => {
      const price = plan.monthlyCents / 100
      return {
        '@type': 'Offer',
        name: plan.name,
        price,
        priceCurrency: catalog.currency,
        // Os pagos são por mês.
        ...(price > 0
          ? {
              priceSpecification: {
                '@type': 'UnitPriceSpecification',
                price,
                priceCurrency: catalog.currency,
                unitCode: 'MON',
              },
            }
          : {}),
      }
    }),
  }
}

/** Um bloco de dados dentro de `<script>`: nada nele pode fechar a tag ou abrir um comentário de HTML. */
export function scriptJson(data: unknown): string {
  return JSON.stringify(data).replace(/</g, '\\u003c').replace(/>/g, '\\u003e').replace(/&/g, '\\u0026')
}

export function headHtml(brand: Brand = BRAND, catalog: PlansLike = plansData): string {
  const title = fill(SITE_TITLE, brand)
  const description = fill(brand.description, brand)
  const url = siteUrl(brand)
  const image = url && OG_IMAGE ? { ...OG_IMAGE, href: new URL(OG_IMAGE.path.replace(/^\//, ''), url).href } : null
  const tags = [
    `<title>${escapeHtml(title)}</title>`,
    `<meta name="description" content="${escapeHtml(description)}" />`,
    url ? `<link rel="canonical" href="${escapeHtml(url)}" />` : '',
    `<meta name="theme-color" content="${COLORS.canvas}" />`,
    `<meta name="apple-mobile-web-app-title" content="${escapeHtml(brand.name)}" />`,
    `<meta property="og:type" content="website" />`,
    `<meta property="og:locale" content="pt_BR" />`,
    `<meta property="og:site_name" content="${escapeHtml(brand.name)}" />`,
    `<meta property="og:title" content="${escapeHtml(title)}" />`,
    `<meta property="og:description" content="${escapeHtml(description)}" />`,
    url ? `<meta property="og:url" content="${escapeHtml(url)}" />` : '',
    image ? `<meta property="og:image" content="${escapeHtml(image.href)}" />` : '',
    image ? `<meta property="og:image:width" content="${image.width}" />` : '',
    image ? `<meta property="og:image:height" content="${image.height}" />` : '',
    image ? `<meta property="og:image:alt" content="${escapeHtml(fill(image.alt, brand))}" />` : '',
    `<meta name="twitter:card" content="${image ? 'summary_large_image' : 'summary'}" />`,
    // Bloco de dados (não é código): a CSP não executa e o navegador não reclama.
    `<script type="application/ld+json">${scriptJson(jsonLd(brand, catalog))}</script>`,
  ]
  return tags.filter(Boolean).join('\n    ')
}

/** O mapa do site (só com o domínio): uma página só, a de apresentação. `lastmod` é a data do build (AAAA-MM-DD). */
export function sitemapXml(url: string, lastmod: string): string {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(lastmod)) throw new Error(`sitemapXml: data inválida ${lastmod}`)
  return [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    `  <url><loc>${escapeHtml(url)}</loc><lastmod>${lastmod}</lastmod></url>`,
    '</urlset>',
    '',
  ].join('\n')
}

/** O robots.txt com a linha do mapa do site (uma vez só). */
export function robotsWithSitemap(robots: string, url: string): string {
  const line = `Sitemap: ${new URL('sitemap.xml', url).href}`
  if (robots.split(/\r?\n/).some((l) => l.trim() === line)) return robots
  return `${robots.replace(/\s*$/, '')}\n${line}\n`
}

/** Texto seguro dentro do HTML e de atributos entre aspas duplas. */
export function escapeHtml(text: string): string {
  return text.replace(/[&<>"']/g, (ch) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch] ?? ch)
}
