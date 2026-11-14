import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { HERO_COPY, HeroSection } from './HeroSection'
import { REPLAY_LABEL, STAGE_LABEL } from './HeroStage'
import { DUST_VAR, POSTER_VAR, cardVars, dustVars, posterVars, starVars } from './cardVars'
import { DUST, TIMELINE } from './config'
import { DIGIT_FONT_STACK, decodeDigitsImage, digitsImage, digitsSvg } from './digits'
import { DUST_SIZE_IDS, dustField } from './dust'
import { HERO_CARDS, SYSTEM_SIZE_IDS, referenceSystem } from './system'
import { POSTER_TIERS, posterGroups } from '../particles/poster'

// O herói como sai do servidor (spec v2, seção 1): quatro coisas e o quadro parado do sistema, mais o que a história
// usa (a poeira de dados, o cartaz do céu e o botão de ver de novo, escondido).
const host = document.createElement('div')
host.innerHTML = renderToStaticMarkup(<HeroSection />)
const hero = host.querySelector('section') as HTMLElement
const stage = hero.querySelector('.hero__stage') as HTMLElement

/** O SVG que uma variável CSS de máscara carrega, já como documento. */
const maskSvg = (el: HTMLElement, name: string): SVGSVGElement => {
  const value = el.style.getPropertyValue(name)
  const doc = new DOMParser().parseFromString(decodeDigitsImage(value), 'image/svg+xml')
  expect(doc.querySelector('parsererror'), `${name} não é um SVG bem formado`).toBeNull()
  return doc.documentElement as unknown as SVGSVGElement
}

describe('herói: o texto', () => {
  it('H1 em dois tons, uma linha de apoio e uma ação; sem rótulo, sem caixa, sem legenda', () => {
    expect(hero.id).toBe('inicio')
    expect(hero.getAttribute('aria-labelledby')).toBe('inicio-titulo')
    expect(hero.getAttribute('data-surface')).toBe('noite')
    expect(hero.querySelector('h1#inicio-titulo')?.textContent).toBe('Sua empresa em órbita. A Luvela no centro.')
    expect(hero.querySelector('.hero__sub')?.textContent).toBe(HERO_COPY.sub)
    expect(HERO_COPY.sub).toBe('A IA que gerencia o dia a dia: atende seus clientes, organiza a agenda, cobra e avisa. Você só confirma.')
    expect(hero.querySelectorAll('[data-cta="hero"]')).toHaveLength(1)
    expect(hero.querySelectorAll('textarea, input, .t-label')).toHaveLength(0)
  })

  it('o H1 é texto puro do servidor, em duas linhas, sem nada que o anime', () => {
    const h1 = hero.querySelector('h1') as HTMLElement
    expect(Array.from(h1.children, (el) => el.tagName)).toEqual(['SPAN', 'SPAN'])
    expect(h1.querySelector('[data-reveal], [data-decode], [data-enhance]')).toBeNull()
    expect(h1.closest('[data-reveal], [data-decode]')).toBeNull()
  })

  it('o texto vem antes do palco no DOM', () => {
    const copy = hero.querySelector('.hero__copy') as HTMLElement
    expect(copy.compareDocumentPosition(stage) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })
})

describe('herói: a poeira de dados', () => {
  it('um campo por largura: uma imagem de máscara com UM <text>, a string de dígitos e as listas x e y do campo', () => {
    for (const size of DUST_SIZE_IDS) {
      const field = dustField(size)
      const svg = maskSvg(hero, DUST_VAR[size])
      expect(svg.getAttribute('width')).toBe(String(field.width))
      expect(svg.getAttribute('height')).toBe(String(field.height))
      const texts = svg.querySelectorAll('text')
      expect(texts).toHaveLength(1)
      expect(texts[0].textContent).toBe(field.text)
      expect(texts[0].textContent).toMatch(/^[01]+$/)
      expect(texts[0].getAttribute('x')).toBe(field.x)
      expect(texts[0].getAttribute('y')).toBe(field.y)
      // 12 px, na mono do sistema, brancos (a máscara usa o alfa), centrados no ponto.
      expect(svg.getAttribute('font-size')).toBe(String(DUST.fontPx))
      expect(svg.getAttribute('font-family')).toBe(DIGIT_FONT_STACK)
      expect(svg.getAttribute('fill')).toBe('#fff')
      expect(svg.getAttribute('text-anchor')).toBe('middle')
      expect(svg.querySelector('style')?.textContent).toContain('dominant-baseline:central')
    }
    expect(hero.getAttribute('style')).toBe(renderStyle(dustVars() as Record<string, string>))
  })

  it('a poeira é um bloco por largura, do tamanho do campo e centrado no herói; tudo aria-hidden', () => {
    const dust = hero.querySelector('.hero__dust') as HTMLElement
    expect(dust.getAttribute('aria-hidden')).toBe('true')
    const blocks = Array.from(dust.children) as HTMLElement[]
    expect(blocks.map((b) => b.className)).toEqual(DUST_SIZE_IDS.map((size) => `hero__dust-field hero__dust-field--${size}`))
    blocks.forEach((block, i) => {
      const field = dustField(DUST_SIZE_IDS[i])
      expect(block.style.width).toBe(`${field.width}px`)
      expect(block.style.height).toBe(`${field.height}px`)
      expect(block.style.marginLeft).toBe(`${-field.width / 2}px`)
      expect(block.textContent).toBe('')
      expect(block.children).toHaveLength(0)
    })
  })

  it('nenhum texto de dígitos na página: os dígitos são máscara, e o H1 continua sendo o maior texto da tela (o LCP)', () => {
    expect(hero.querySelectorAll('svg text')).toHaveLength(0)
    const walker = document.createTreeWalker(hero, NodeFilter.SHOW_TEXT)
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      expect((node.textContent ?? '').trim(), 'um nó de texto só com dígitos').not.toMatch(/^[01\s]{4,}$/)
    }
  })

  it('a lanterna são blocos com a MESMA máscara (nenhuma cópia dos dígitos), só nas larguras com ponteiro', () => {
    const lantern = hero.querySelector('.hero__lantern') as HTMLElement
    expect(lantern.getAttribute('aria-hidden')).toBe('true')
    expect(Array.from(lantern.children, (el) => el.className)).toEqual(['hero__dust-field hero__dust-field--mid', 'hero__dust-field hero__dust-field--desktop'])
    // A imagem de cada campo aparece uma vez só no HTML (na seção): a poeira e a lanterna leem a mesma variável.
    for (const size of DUST_SIZE_IDS) expect(hero.outerHTML.split(dustField(size).x).length - 1, size).toBe(1)
  })

  it('a poeira fica atrás do texto e do palco (vem antes no DOM) e não tem cor quente nem verde', () => {
    const dust = hero.querySelector('.hero__dust') as HTMLElement
    const copy = hero.querySelector('.hero__copy') as HTMLElement
    expect(dust.compareDocumentPosition(copy) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(hero.getAttribute('style')).not.toMatch(/F5A23A|D9481C|green|%230f0|00ff00/i)
  })

  it('a imagem de dígitos vai e volta inteira (o que não pode ir cru numa data URI é trocado)', () => {
    const value = digitsImage('100%', '100%', [{ text: '01', x: '12.5% 40%', y: '3% 97.1%', opacity: 0.38 }])
    expect(value.startsWith('url("data:image/svg+xml,')).toBe(true)
    expect(value.slice(5, -2)).not.toMatch(/[<>#"]/)
    expect(value).toContain('12.5%25 40%25')
    expect(decodeDigitsImage(value)).toBe(digitsSvg('100%', '100%', [{ text: '01', x: '12.5% 40%', y: '3% 97.1%', opacity: 0.38 }]))
    expect(() => decodeDigitsImage('url(x.png)')).toThrow()
  })
})

describe('herói: o palco no estado final', () => {
  it('os ganchos: hero + scrub, --p em 0, motor "static", sem fase (o realce é quem escreve)', () => {
    expect(stage.getAttribute('data-enhance')).toBe('hero scrub')
    expect(stage.getAttribute('data-scrub')).toBe('hero')
    expect(stage.getAttribute('data-engine')).toBe('static')
    expect(stage.getAttribute('style')).toContain('--p:0')
    expect(stage.hasAttribute('data-phase')).toBe(false)
    expect(stage.hasAttribute('data-started-at')).toBe(false)
    expect(stage.querySelector('canvas')).toBeNull()
  })

  it('o sistema é uma imagem só, com o nome da spec; o resto é decoração', () => {
    const system = stage.querySelector('[role="img"]') as HTMLElement
    expect(system.getAttribute('aria-label')).toBe(STAGE_LABEL)
    expect(STAGE_LABEL).toContain('um planeta em forma de lua que segura uma luz acesa')
    for (const child of system.children) expect(child.getAttribute('aria-hidden'), child.className).toBe('true')
  })

  it('um par de SVG por largura de referência, com o planeta, a luz chama e as órbitas pontilhadas', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      const s = referenceSystem(size)
      const back = stage.querySelector(`.hero__svg--back.hero__svg--${size}`) as SVGElement
      const front = stage.querySelector(`.hero__svg--front.hero__svg--${size}`) as SVGElement
      expect(back.getAttribute('viewBox')).toBe(`0 0 ${s.w} ${s.h}`)
      expect(front.getAttribute('viewBox')).toBe(`0 0 ${s.w} ${s.h}`)
      // Atrás: duas meias órbitas. Na frente: duas fora do disco e a de dentro por cima do crescente, em noite.
      expect(back.querySelectorAll('path[stroke-dasharray="0 7.5"]')).toHaveLength(2)
      expect(front.querySelectorAll('path[stroke-dasharray="0 7.5"]')).toHaveLength(3)
      expect(front.querySelectorAll('path[stroke="#0B1530"]')).toHaveLength(1)
      for (const path of [...back.querySelectorAll('path[stroke-dasharray]'), ...front.querySelectorAll('path[stroke-dasharray]')]) {
        expect(path.getAttribute('stroke-width')).toBe('1.9')
        expect(path.getAttribute('stroke-linecap')).toBe('round')
        expect(path.getAttribute('vector-effect')).toBe('non-scaling-stroke')
      }
      const light = front.querySelector('circle[fill="#F5A23A"]') as SVGElement
      expect(Number(light.getAttribute('r'))).toBeCloseTo(0.2 * s.R, 1)
      // A malha: seis latitudes e um meridiano.
      expect(front.querySelectorAll('[data-planet] ellipse')).toHaveLength(7)
      expect(front.querySelector('[data-glow]')).not.toBeNull()
    }
    // Uma luz quente só por desenho, e nenhuma urucum na noite.
    expect(stage.innerHTML).not.toContain('#D9481C')
  })

  it('a âncora da luz existe uma vez só', () => {
    const lights = hero.querySelectorAll('[data-light]')
    expect(lights).toHaveLength(1)
    expect(lights[0].getAttribute('data-light')).toBe('heroi')
    expect(lights[0].getAttribute('style')).toContain('--xd:')
  })

  it('cinco cartões inertes: os da frente com texto, os de trás sem texto nenhum', () => {
    const cards = Array.from(stage.querySelectorAll<HTMLElement>('[data-hero-card]'))
    expect(cards.map((c) => c.dataset.heroCard)).toEqual(HERO_CARDS.map((c) => c.id))
    expect(cards).toHaveLength(TIMELINE.cards.at.length)
    for (const card of cards) {
      expect(card.getAttribute('aria-hidden')).toBe('true')
      expect(card.querySelectorAll('a, button, input')).toHaveLength(0)
      // A casca de dentro (a que acompanha o ponteiro) é o único filho.
      expect(Array.from(card.children, (el) => el.className)).toEqual(['hero__card-in'])
      if (card.dataset.depth === 'back') {
        expect(card.textContent, card.dataset.heroCard).toBe('')
        expect(card.className).toContain('lv-back')
      }
    }
    const text = (id: string) => stage.querySelector(`[data-hero-card="${id}"]`)?.textContent
    expect(text('aprovacao')).toBe('Marcar este lembrete?Ligar para o fornecedor · sex., 9hMarcarAgora não')
    expect(text('mensagem')).toBe('Tem horário amanhã à tarde?cliente · 10:02')
    expect(text('agenda')).toBe('sex.1314h·Marina')
    // A agenda só aparece no desktop.
    expect(stage.querySelector('[data-hero-card="agenda"]')?.getAttribute('data-off')).toBe('p t l')
    expect(stage.querySelector('[data-hero-card="pix"]')?.hasAttribute('data-off')).toBe(false)
  })

  it('cada cartão leva o centro em %, o tamanho em px, o passo da rolagem, o ponto de chegada e a vez no pouso', () => {
    const { style, off } = cardVars(HERO_CARDS[4])
    const vars = style as Record<string, string>
    expect(off).toBe('')
    expect(vars['--wp']).toBe('200px')
    expect(vars['--wd']).toBe('232px')
    expect(vars['--xd']).toMatch(/%$/)
    expect(vars['--sxd']).toMatch(/px$/)
    expect(vars['--sxp']).toBeUndefined()
    expect(vars['--lxd']).toMatch(/px$/)
    expect(vars['--lyp']).toMatch(/px$/)
    // A ordem de pouso é a da lista: nota, pix, mensagem, agenda, aprovação.
    expect(HERO_CARDS.map((card) => (cardVars(card).style as Record<string, string>)['--i'])).toEqual(['0', '1', '2', '3', '4'])
  })
})

describe('herói: o céu de dados (o cartaz) e o ver de novo', () => {
  const sky = stage.querySelector('[data-hero-sky]') as HTMLElement

  it('o céu fica no palco, fora da imagem, é decoração, e vem antes do sistema (por baixo)', () => {
    expect(sky.getAttribute('aria-hidden')).toBe('true')
    expect(sky.parentElement).toBe(stage)
    const system = stage.querySelector('.hero__system') as HTMLElement
    expect(sky.compareDocumentPosition(system) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
  })

  it('o cartaz é o do gerador: uma imagem de máscara por leva, com um <text> por passo de opacidade e as posições em % do palco', () => {
    const groups = posterGroups()
    const poster = sky.querySelector('.hero__poster') as HTMLElement
    expect(poster.textContent).toBe('')
    expect(poster.children).toHaveLength(0)
    expect(sky.getAttribute('style')).toBe(renderStyle(posterVars() as Record<string, string>))
    let seen = 0
    for (const tier of POSTER_TIERS) {
      const svg = maskSvg(sky, POSTER_VAR[tier])
      // Sem viewBox e com 100%: as posições em % acompanham o palco e os dígitos ficam em 12 px.
      expect(svg.hasAttribute('viewBox')).toBe(false)
      expect([svg.getAttribute('width'), svg.getAttribute('height')]).toEqual(['100%', '100%'])
      expect(svg.getAttribute('font-size')).toBe(String(DUST.fontPx))
      const own = groups.filter((g) => g.tier === tier)
      const texts = Array.from(svg.querySelectorAll('text'))
      expect(texts).toHaveLength(own.length)
      texts.forEach((text, i) => {
        expect(text.textContent).toBe(own[i].text)
        expect(text.textContent).toMatch(/^[01]+$/)
        expect(text.getAttribute('x')).toBe(own[i].x)
        expect(text.getAttribute('y')).toBe(own[i].y)
        expect(text.getAttribute('fill-opacity')).toBe(String(own[i].opacity))
      })
      seen += texts.length
    }
    expect(seen).toBe(groups.length)
  })

  it('a estrela quente do cartaz é um ponto só, posto em % do palco por largura, e não é uma segunda luz', () => {
    const stars = sky.querySelectorAll('.hero__star')
    expect(stars).toHaveLength(1)
    expect(stars[0].hasAttribute('data-light')).toBe(false)
    const vars = starVars() as Record<string, string>
    for (const letter of ['p', 't', 'l', 'd']) {
      expect(vars[`--x${letter}`]).toMatch(/%$/)
      expect(stars[0].getAttribute('style')).toContain(`--x${letter}:${vars[`--x${letter}`]}`)
    }
  })

  it('o botão de ver de novo: só o ícone, com nome, fora da imagem, escondido até o realce mostrar', () => {
    const buttons = hero.querySelectorAll('button')
    expect(buttons).toHaveLength(1)
    const replay = buttons[0]
    expect(replay.getAttribute('aria-label')).toBe(REPLAY_LABEL)
    expect(REPLAY_LABEL).toBe('Ver a animação de novo')
    expect(replay.getAttribute('type')).toBe('button')
    expect(replay.hidden).toBe(true)
    expect(replay.hasAttribute('data-js-only')).toBe(true)
    expect(replay.textContent).toBe('')
    expect(replay.querySelector('svg')?.getAttribute('aria-hidden')).toBe('true')
    expect(replay.parentElement).toBe(stage)
    expect(replay.closest('[role="img"]')).toBeNull()
    // Nada de "Pausar": a história roda uma vez e para sozinha.
    expect(hero.innerHTML).not.toMatch(/Pausar/i)
  })
})

/** Como o React escreve um objeto de variáveis CSS no atributo `style` (o que o navegador lê de volta). */
function renderStyle(vars: Record<string, string>): string {
  const probe = document.createElement('div')
  probe.innerHTML = renderToStaticMarkup(<i style={vars} />)
  return (probe.firstElementChild as HTMLElement).getAttribute('style') ?? ''
}
