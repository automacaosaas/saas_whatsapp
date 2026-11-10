import { renderToString } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { ROBOT_PARTS } from '../../components/robot/geometry'
import { BRAND, fill } from '../brand'
import { F3_NEXO } from '../particles/formations'
import { HeroSection } from './HeroSection'
import { NEXO_LABELS, STAGE_HEIGHT } from './HeroStage'
import { STAGE_SIZES } from './config'
import { CONTROL_LABELS, FACE_BUTTON_LABEL, HERO_COPY, STAGE_LABEL } from './phrases'

// O herói como sai do servidor (docs/MIRA_SITE.md, seção 4.2): o texto exato, o palco com o cartaz, o canvas e o robô,
// os controles escondidos até o realce ligar e nenhuma armadilha de acessibilidade.

function page() {
  const host = document.createElement('div')
  host.innerHTML = renderToString(<HeroSection />)
  document.body.replaceChildren(host)
  return host
}

describe('o herói no HTML do servidor', () => {
  it('um H1 só, com o texto da spec, e o sub com o nome pela gramática da marca', () => {
    const host = page()
    const h1s = host.querySelectorAll('h1')
    expect(h1s).toHaveLength(1)
    expect(h1s[0].textContent).toBe('A IA que aprende a sua empresa.')
    expect(host.querySelector('section')?.getAttribute('aria-labelledby')).toBe(h1s[0].id)
    expect(host.textContent).toContain(fill(HERO_COPY.sub))
    expect(host.textContent).toContain(HERO_COPY.overline)
    expect(host.textContent).toContain(HERO_COPY.trust.join(' · '))
  })

  it('os botões: "Criar conta grátis" leva o texto do chat; "Ver como funciona" vai para a seção', () => {
    const host = page()
    const links = Array.from(host.querySelectorAll('a'))
    const primary = links.find((a) => a.textContent === HERO_COPY.primary)
    const secondary = links.find((a) => a.textContent === HERO_COPY.secondary)
    expect(primary?.getAttribute('href')).toBe(BRAND.links.signUp)
    expect(primary?.dataset.handoff).toBe('criar-conta')
    expect(secondary?.getAttribute('href')).toBe('#como-funciona')
  })

  it('o palco: imagem com nome, cartaz, canvas e o robô em SVG; o realce liga pelo data-enhance', () => {
    const host = page()
    const stage = host.querySelector<HTMLElement>('[data-enhance="hero"]')
    expect(stage?.dataset.engine).toBe('static')
    expect(stage?.dataset.phase).toBe('poster')
    const img = host.querySelector('[role="img"]')
    expect(img?.getAttribute('aria-label')).toBe(fill(STAGE_LABEL))
    expect(img?.querySelector('[data-hero="poster"] path')).not.toBeNull()
    expect(img?.querySelector('canvas[data-hero="canvas"]')).not.toBeNull()
    const robot = img?.querySelector('svg[data-robot]')
    expect(robot?.getAttribute('aria-hidden')).toBe('true')
    expect(robot?.getAttribute('data-variant')).toBe('dots')
    expect(robot?.querySelector('[data-part="head"]')).not.toBeNull()
    expect(ROBOT_PARTS.length).toBeGreaterThan(5)
    // Nada focável dentro do role="img".
    expect(img?.querySelector('a, button, [tabindex]')).toBeNull()
  })

  it('o botão do rosto e os controles só aparecem com o realce; o balão não é vivo antes do toque', () => {
    const host = page()
    const face = host.querySelector<HTMLButtonElement>('[data-hero="facebtn"]')
    expect(face?.getAttribute('aria-label')).toBe(fill(FACE_BUTTON_LABEL))
    expect(face?.hidden).toBe(true)
    expect(host.querySelector<HTMLElement>('[data-hero="controls"]')?.hidden).toBe(true)
    const pause = host.querySelector('[data-control="pause"]')
    expect(pause?.getAttribute('aria-label')).toBe(CONTROL_LABELS.pause)
    expect(pause?.getAttribute('aria-pressed')).toBe('false')
    expect(host.querySelector('[data-control="replay"]')?.getAttribute('aria-label')).toBe(CONTROL_LABELS.replay)
    expect(host.querySelector('[data-bubble="live"]')?.getAttribute('aria-live')).toBeNull()
    expect(host.querySelector('[data-hero="bubble"]')?.classList.contains('invisible')).toBe(true)
  })

  it('a legenda e o ministoryboard são decorativos; os ids não se repetem', () => {
    const host = page()
    expect(host.querySelector('[data-hero="caption"]')?.getAttribute('aria-hidden')).toBe('true')
    expect(host.querySelector('[data-hero="caption"]')?.textContent).toContain(fill('{nome}'))
    const ids = Array.from(host.querySelectorAll('[id]'), (el) => el.id)
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('a altura do palco escrita para o Tailwind é a de STAGE_SIZES', () => {
    expect(STAGE_HEIGHT).toBe(
      `h-[${STAGE_SIZES.phone.height}px] md:h-[${STAGE_SIZES.tablet.height}px] lg:h-[${STAGE_SIZES.laptop.height}px] xl:h-[${STAGE_SIZES.desktop.height}px]`,
    )
  })

  it('os nomes do nexo: o centro e os satélites com nome, dentro do quadro', () => {
    const named = F3_NEXO.satellites.filter((s) => s.label).length + 1
    expect(NEXO_LABELS).toHaveLength(named)
    expect(NEXO_LABELS[0].text).toBe(F3_NEXO.hub.label)
    expect(NEXO_LABELS.filter((l) => l.soon).map((l) => l.text)).toEqual(['WhatsApp · em breve'])
    for (const l of NEXO_LABELS) {
      expect(l.x).toBeGreaterThan(0)
      expect(l.x).toBeLessThan(120)
      expect(l.y).toBeGreaterThan(0)
      expect(l.y).toBeLessThan(120)
    }
  })
})
