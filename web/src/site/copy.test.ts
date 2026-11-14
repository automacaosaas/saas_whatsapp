import { afterEach, describe, expect, it, vi } from 'vitest'
import type { SiteMode } from './brand'

// As regras de texto e de marca da página pronta (spec v2, 7.1), nos dois builds. Roda sobre o HTML que o servidor
// desenha: conforme as seções chegam, as mesmas regras passam a valer para elas.

async function page(mode: SiteMode): Promise<Document> {
  vi.resetModules()
  if (mode === 'vitrine') vi.stubGlobal('__SITE_MODE__', 'vitrine')
  const { render } = await import('./entry-server')
  return new DOMParser().parseFromString(`<body>${render().body}</body>`, 'text/html')
}

/** O texto que a pessoa lê (sem o que é só para leitor de tela repetido em atributo). */
const textOf = (doc: Document) => (doc.body.textContent ?? '').replace(/\s+/g, ' ')

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetModules()
})

describe.each(['app', 'vitrine'] as const)('texto e marca da página (%s)', (mode) => {
  it('nenhuma palavra de estado, de exemplo ou do nome antigo; nenhum número inventado', async () => {
    const doc = await page(mode)
    const text = textOf(doc)
    const withoutStatus = text.replace(/Abre em breve/g, '')
    for (const banned of [/em breve/i, /em teste/i, /exemplo/i, /simulaç/i, /demonstraç/i, /\bMira\b/, /pedidos à/i, /atendimentos por mês/i, /empresas que usam/i]) {
      expect(withoutStatus, String(banned)).not.toMatch(banned)
    }
    // Sem porcentagem em lugar nenhum da página.
    expect(text).not.toMatch(/\d\s?%/)
    // "Abre em breve": só na vitrine, e só pelo componente da ação principal.
    const count = (text.match(/Abre em breve/g) ?? []).length
    if (mode === 'app') expect(count).toBe(0)
    else {
      expect(count).toBeGreaterThanOrEqual(1)
      expect(count).toBeLessThanOrEqual(2)
      expect(doc.querySelectorAll('[data-status]')).toHaveLength(count)
      for (const status of doc.querySelectorAll('[data-status]')) expect(status.closest('a, button')).toBeNull()
    }
  })

  it('um H1; os atributos de nome acessível não trazem palavra proibida', async () => {
    const doc = await page(mode)
    expect(doc.querySelectorAll('h1')).toHaveLength(1)
    for (const el of doc.querySelectorAll('[aria-label]')) {
      expect(el.getAttribute('aria-label')).not.toMatch(/exemplo|simulaç|demonstraç|em breve|\bMira\b/i)
    }
  })

  it('quem fala com um cliente se apresenta como "assistente virtual (IA)"', async () => {
    const doc = await page(mode)
    const customer = doc.querySelector('[data-phone="cliente"]')
    expect(customer).not.toBeNull()
    expect(customer?.textContent).toContain('assistente virtual (IA)')
  })

  it('uma luz por seção: [data-light] só com os três nomes, no máximo um por seção', async () => {
    const doc = await page(mode)
    const lights = Array.from(doc.querySelectorAll('[data-light]'))
    for (const light of lights) expect(['heroi', 'cerebro', 'comecar']).toContain(light.getAttribute('data-light'))
    expect(new Set(lights.map((l) => l.getAttribute('data-light'))).size).toBe(lights.length)
    for (const section of doc.querySelectorAll('main > section')) expect(section.querySelectorAll('[data-light]').length, section.id).toBeLessThanOrEqual(1)
    expect(doc.querySelector('#inicio [data-light="heroi"]')).not.toBeNull()
    // A navegação e o rodapé não têm luz.
    expect(doc.querySelector('header [data-light], footer [data-light]')).toBeNull()
  })

  it('chama só sobre a noite; nenhuma marca de terceiros desenhada', async () => {
    const doc = await page(mode)
    for (const el of doc.querySelectorAll('[fill="#F5A23A"], [stop-color="#F5A23A"]')) {
      expect(el.closest('[data-surface="noite"]'), 'chama fora da noite').not.toBeNull()
    }
    // Sem imagem de fora, sem <img> (o logo e os ícones são SVG em linha).
    expect(doc.querySelectorAll('img, picture, video, iframe')).toHaveLength(0)
    expect(doc.body.innerHTML).not.toMatch(/simple-icons|#25D366|whatsapp\.com|instagram\.com|google\.com/i)
  })

  it('os dígitos soltos da poeira de dados são sempre aria-hidden', async () => {
    const doc = await page(mode)
    const walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = (node.textContent ?? '').trim()
      if (text.length >= 4 && /^[01\s]+$/.test(text)) {
        expect((node.parentElement as Element).closest('[aria-hidden="true"]'), `dígitos expostos: "${text.slice(0, 20)}"`).not.toBeNull()
      }
    }
  })

  it(mode === 'vitrine' ? 'vitrine: nenhum link de conta, nenhum campo de texto' : 'app: o herói tem um link só para criar a conta e nenhum campo', async () => {
    const doc = await page(mode)
    if (mode === 'vitrine') {
      expect(doc.body.innerHTML).not.toMatch(/\/entrar|\/criar-conta/)
      expect(doc.querySelectorAll('textarea, input')).toHaveLength(0)
      expect(textOf(doc)).not.toMatch(/Entrar|Criar conta/)
    } else {
      const hero = doc.querySelector('#inicio') as HTMLElement
      expect(Array.from(hero.querySelectorAll('a'), (a) => a.getAttribute('href'))).toEqual(['/criar-conta'])
      expect(hero.querySelectorAll('textarea, input')).toHaveLength(0)
    }
    // Nos dois builds o herói só tem um botão: o de ver a animação de novo, que nasce escondido (o realce o mostra).
    const buttons = Array.from((doc.querySelector('#inicio') as HTMLElement).querySelectorAll('button'))
    expect(buttons.map((b) => b.getAttribute('aria-label'))).toEqual(['Ver a animação de novo'])
    expect(buttons[0].hasAttribute('hidden')).toBe(true)
    expect(doc.body.textContent).not.toMatch(/Pausar/i)
  })
})
