import { describe, expect, it } from 'vitest'
import { SCRUB, TIMELINE } from './config'
import {
  CARD_PAD,
  HERO_CARDS,
  LAND_BEHIND_DEG,
  LAND_MAX_PX_PHONE,
  LATTICE,
  ORBIT_DOTS,
  SCRUB_ORBIT_DEG,
  SYSTEM_SIZES,
  SYSTEM_SIZE_IDS,
  cardPlacement,
  cardRect,
  computeSystem,
  orbitPoint,
  planetAt,
  rectDistance,
  rectsOverlap,
  referenceSystem,
  sizeFor,
  stageBox,
} from './system'
import type { Rect } from './system'

// A geometria do herói (spec v2, 1.2): as regras valem nas oito larguras de conferência.
const WIDTHS = [360, 390, 430, 768, 1024, 1280, 1440, 1920]

const visible = (width: number) =>
  HERO_CARDS.map((card) => ({ card, rect: cardRect(card, width) })).filter((x): x is { card: (typeof HERO_CARDS)[number]; rect: Rect } => x.rect !== null)

describe('o sistema (computeSystem)', () => {
  it('a tabela da spec: raio, centro e órbitas em cada palco de referência', () => {
    expect(referenceSystem('phone')).toMatchObject({ R: 60, cx: 195, cy: 152, outer: { rx: 183, ry: 80.52 }, inner: { rx: 109.8, ry: 48.31 } })
    expect(referenceSystem('tablet')).toMatchObject({ R: 84, cx: 384, cy: 211.6, outer: { rx: 344, ry: 123.84 }, inner: { rx: 199.52 } })
    expect(referenceSystem('laptop')).toMatchObject({ R: 96, cx: 512, cy: 216.2, outer: { rx: 362, ry: 115.84 } })
    expect(referenceSystem('desktop')).toMatchObject({ R: 104, cx: 720, cy: 216.2, outer: { rx: 520, ry: 161.2 }, inner: { rx: 301.6, ry: 93.5 } })
  })

  it('a luz fica no colo da lua, com 0,2 R, e o lado da noite é o corte do símbolo', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      const s = referenceSystem(size)
      expect(s.light.r).toBeCloseTo(0.2 * s.R, 5)
      expect(s.light.x).toBeCloseTo(s.cx - 2.72 * s.k, 1)
      expect(s.light.y).toBeCloseTo(s.cy + 6 * s.k, 1)
      expect(s.night.r).toBeCloseTo(0.8 * s.R, 5)
      // A luz está dentro do disco e dentro do lado da noite.
      expect(Math.hypot(s.light.x - s.cx, s.light.y - s.cy) + s.light.r).toBeLessThan(s.R)
      expect(Math.hypot(s.light.x - s.night.x, s.light.y - s.night.y) + s.light.r).toBeLessThan(s.night.r)
    }
  })

  it('o tamanho sai da largura; a caixa escala e nunca passa do máximo', () => {
    expect([360, 767, 768, 1023, 1024, 1279, 1280, 1920].map(sizeFor)).toEqual(['phone', 'phone', 'tablet', 'tablet', 'laptop', 'laptop', 'desktop', 'desktop'])
    expect(stageBox(360)).toMatchObject({ size: 'phone', width: 360 })
    expect(stageBox(600)).toMatchObject({ size: 'phone', width: 430 })
    expect(stageBox(1280).height).toBeCloseTo((1280 * 460) / 1440, 5)
    expect(stageBox(1920)).toMatchObject({ size: 'desktop', width: 1440, height: 460, scale: 1 })
    expect(computeSystem(1440, 460)).toEqual(referenceSystem('desktop'))
  })

  it('90° é a frente (embaixo do centro) e 270° é atrás (em cima)', () => {
    const s = referenceSystem('desktop')
    expect(orbitPoint(s, 'outer', 90).y).toBeGreaterThan(s.cy)
    expect(orbitPoint(s, 'outer', 270).y).toBeLessThan(s.cy)
  })
})

describe('os cartões em órbita', () => {
  it('cinco no desktop, quatro nos outros; os de trás são o Pix e a nota', () => {
    expect(visible(1440).map((x) => x.card.id).sort()).toEqual(['agenda', 'aprovacao', 'mensagem', 'nota', 'pix'])
    for (const width of [390, 768, 1024]) expect(visible(width).map((x) => x.card.id).sort()).toEqual(['aprovacao', 'mensagem', 'nota', 'pix'])
    expect(HERO_CARDS.filter((c) => c.depth === 'back').map((c) => c.id).sort()).toEqual(['nota', 'pix'])
    // A ordem da lista é a ordem de pouso da história.
    expect(HERO_CARDS.map((c) => c.id)).toEqual(['nota', 'pix', 'mensagem', 'agenda', 'aprovacao'])
  })

  it.each(WIDTHS)('%i px: todo cartão dentro do palco, com 8 px de folga', (width) => {
    const box = stageBox(width)
    for (const { card, rect } of visible(width)) {
      expect(rect.x, card.id).toBeGreaterThanOrEqual(CARD_PAD - 0.01)
      expect(rect.y, card.id).toBeGreaterThanOrEqual(CARD_PAD - 0.01)
      expect(rect.x + rect.w, card.id).toBeLessThanOrEqual(box.width - CARD_PAD + 0.01)
      expect(rect.y + rect.h, card.id).toBeLessThanOrEqual(box.height - CARD_PAD + 0.01)
    }
  })

  it.each(WIDTHS)('%i px: nenhum cartão encosta no disco do planeta (R + 8) nem cobre a luz', (width) => {
    const planet = planetAt(width)
    for (const { card, rect } of visible(width)) {
      expect(rectDistance(rect, planet.cx, planet.cy), card.id).toBeGreaterThanOrEqual(planet.r + 8)
      expect(rectDistance(rect, planet.light.x, planet.light.y), card.id).toBeGreaterThan(planet.light.r)
    }
  })

  it.each(WIDTHS.filter((w) => w >= 768))('%i px: os cartões da frente não se sobrepõem', (width) => {
    const front = visible(width).filter((x) => x.card.depth === 'front')
    for (let i = 0; i < front.length; i++) {
      for (let j = i + 1; j < front.length; j++) {
        expect(rectsOverlap(front[i].rect, front[j].rect), `${front[i].card.id} × ${front[j].card.id}`).toBe(false)
      }
    }
  })

  it('no celular os quatro cartões estão nos retângulos da spec (390 × 380)', () => {
    const at = (id: string) => cardRect(HERO_CARDS.find((c) => c.id === id) as (typeof HERO_CARDS)[number], 390)
    // O centro é guardado em % com duas casas: a volta para px fica a centésimos do retângulo da spec.
    const near = (rect: Rect | null, [x, y, w, h]: number[]) => {
      expect(rect).not.toBeNull()
      expect(rect?.x).toBeCloseTo(x, 1)
      expect(rect?.y).toBeCloseTo(y, 1)
      expect(rect).toMatchObject({ w, h })
    }
    near(at('mensagem'), [12, 226, 184, 56])
    near(at('pix'), [286, 70, 92, 58])
    near(at('nota'), [20, 60, 64, 86])
    // A aprovação pede 240 + 134 = 374 de fundo; a folga de 8 px a sobe 2 px.
    const aprovacao = at('aprovacao') as Rect
    expect(aprovacao.x).toBeCloseTo(178, 0)
    expect(aprovacao.y + aprovacao.h).toBeLessThanOrEqual(380 - CARD_PAD + 0.01)
    expect(at('agenda')).toBeNull()
  })

  it('na rolagem cada cartão anda +16° na própria órbita; no celular, nada', () => {
    for (const card of HERO_CARDS) {
      expect(cardPlacement(card, 'phone')?.sx ?? 0).toBe(0)
      const place = cardPlacement(card, 'desktop')
      if (!place) continue
      expect(Math.hypot(place.sx, place.sy)).toBeGreaterThan(10)
      expect(Math.hypot(place.sx, place.sy)).toBeLessThan(160)
    }
  })

  it('na história cada cartão chega de 26° atrás na própria órbita (o mesmo sentido da rolagem)', () => {
    expect(LAND_BEHIND_DEG).toBe(TIMELINE.cards.behindDeg)
    expect(SCRUB_ORBIT_DEG).toBe(SCRUB.orbitDeg)
    for (const size of ['tablet', 'laptop', 'desktop'] as const) {
      const system = referenceSystem(size)
      for (const card of HERO_CARDS) {
        const where = card.place[size]
        const place = cardPlacement(card, size)
        if (!where || !place) continue
        const at = orbitPoint(system, where.orbit, where.deg)
        const behind = orbitPoint(system, where.orbit, where.deg - LAND_BEHIND_DEG)
        expect(place.lx).toBeCloseTo(behind.x - at.x, 1)
        expect(place.ly).toBeCloseTo(behind.y - at.y, 1)
        expect(Math.hypot(place.lx, place.ly)).toBeGreaterThan(20)
        expect(Math.hypot(place.lx, place.ly)).toBeLessThan(260)
        // O pouso e a rolagem andam no mesmo sentido da órbita: de onde ele veio fica do lado oposto de para onde vai.
        expect(place.lx * place.sx + place.ly * place.sy).toBeLessThan(0)
      }
    }
    // O cartão de aprovação do desktop (órbita de fora, 30°) vem de cima e da direita.
    const aprovacao = cardPlacement(HERO_CARDS[4], 'desktop')
    expect(aprovacao?.lx).toBeGreaterThan(40)
    expect(aprovacao?.ly).toBeLessThan(-40)
  })

  it('no celular o pouso é curto (até 44 px): nenhum cartão atravessa a tela', () => {
    for (const card of HERO_CARDS) {
      const place = cardPlacement(card, 'phone')
      if (!place) continue
      const length = Math.hypot(place.lx, place.ly)
      expect(length).toBeGreaterThan(8)
      expect(length).toBeLessThanOrEqual(LAND_MAX_PX_PHONE + 0.02)
    }
  })

  it('o centro de cada cartão é guardado em % do palco de referência', () => {
    for (const size of SYSTEM_SIZE_IDS) {
      for (const card of HERO_CARDS) {
        const place = cardPlacement(card, size)
        if (!place) continue
        expect(place.xPct).toBeGreaterThan(0)
        expect(place.xPct).toBeLessThan(100)
        expect(place.yPct).toBeGreaterThan(0)
        expect(place.yPct).toBeLessThan(100)
        expect(place.w).toBeLessThanOrEqual(SYSTEM_SIZES[size].width)
      }
    }
  })
})

describe('os pontos do desenho (o SVG e o motor leem os mesmos números)', () => {
  it('órbitas: um ponto de 1,9 px a cada 7,5 px de tela, luar a 50% (dentro) e 38% (fora)', () => {
    expect(ORBIT_DOTS).toEqual({ dash: 7.5, width: 1.9, inner: 0.5, outer: 0.38 })
  })

  it('malha do lado da noite: seis latitudes e um meridiano, girados −22°, luar a 22%, um ponto a cada 7 px', () => {
    expect(LATTICE.latitudes).toHaveLength(6)
    expect(LATTICE).toMatchObject({ tiltDeg: -22, opacity: 0.22, dash: 7 })
    expect(LATTICE.dashPhone).toBeLessThan(LATTICE.dash)
  })
})
