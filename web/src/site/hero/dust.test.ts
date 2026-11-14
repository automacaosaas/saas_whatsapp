import { describe, expect, it } from 'vitest'
import { DUST, SEED } from './config'
import { DUST_LAYOUTS, DUST_SIZE_IDS, dustField, dustSizeFor, inDustMask, visibleDust } from './dust'
import { stageBox, referenceSystem } from './system'

// A poeira de dados do céu do herói (spec v2, 1.2 e 4.7): o mesmo campo para a mesma semente, só "0" e "1", nada
// dentro das máscaras.

describe('poeira de dados: o campo', () => {
  it('é sempre o mesmo para a mesma semente, e outro com outra semente', () => {
    for (const size of DUST_SIZE_IDS) {
      const a = dustField(size, SEED)
      const b = dustField(size, SEED)
      expect(b.text).toBe(a.text)
      expect(b.x).toBe(a.x)
      expect(b.y).toBe(a.y)
      const other = dustField(size, SEED + 1)
      expect(`${other.text}|${other.x}`).not.toBe(`${a.text}|${a.x}`)
    }
  })

  it('só tem "0" e "1", com os dois presentes, e um número por dígito nas listas x e y', () => {
    for (const size of DUST_SIZE_IDS) {
      const field = dustField(size)
      expect(field.text).toMatch(/^[01]+$/)
      expect(field.text).toContain('0')
      expect(field.text).toContain('1')
      expect(field.x.split(' ')).toHaveLength(field.text.length)
      expect(field.y.split(' ')).toHaveLength(field.text.length)
      expect(field.digits).toHaveLength(field.text.length)
      // Inteiros (poucos bytes no HTML) e dentro do campo.
      for (const d of field.digits) {
        expect(Number.isInteger(d.x) && Number.isInteger(d.y)).toBe(true)
        expect(d.x).toBeGreaterThanOrEqual(-DUST.jitterPx)
        expect(d.x).toBeLessThanOrEqual(field.width + DUST.jitterPx)
        expect(d.y).toBeGreaterThanOrEqual(0)
        expect(d.y).toBeLessThanOrEqual(field.height + DUST.jitterPx)
      }
    }
  })

  it('a quantidade à vista fica perto da spec: cerca de 90 em 1440, 60 em 768 e 36 em 390', () => {
    const count = (size: 'phone' | 'mid' | 'desktop') => {
      const { width, height } = DUST_LAYOUTS[size].reference
      return visibleDust(dustField(size), width, height)
    }
    expect(count('desktop')).toBeGreaterThanOrEqual(70)
    expect(count('desktop')).toBeLessThanOrEqual(110)
    expect(count('mid')).toBeGreaterThanOrEqual(40)
    expect(count('mid')).toBeLessThanOrEqual(75)
    // No celular o texto ocupa a largura toda: a poeira fica só em volta do palco (menos que os 36 da spec).
    expect(count('phone')).toBeGreaterThanOrEqual(12)
    expect(count('phone')).toBeLessThanOrEqual(44)
  })

  it('a grade tem 64 px: nenhum par de dígitos fica colado', () => {
    for (const size of DUST_SIZE_IDS) {
      const { digits } = dustField(size)
      let nearest = Number.POSITIVE_INFINITY
      for (let i = 0; i < digits.length; i += 1) {
        for (let j = i + 1; j < digits.length; j += 1) nearest = Math.min(nearest, Math.hypot(digits[i].x - digits[j].x, digits[i].y - digits[j].y))
      }
      expect(nearest).toBeGreaterThanOrEqual(DUST.gridPx - 4 * DUST.jitterPx)
    }
  })

  it('a mesma casa tem o mesmo dígito nos três campos (mudar a largura não embaralha)', () => {
    const key = (field: ReturnType<typeof dustField>) => new Map(field.digits.map((d) => [`${d.x - field.width / 2},${d.y}`, d.char]))
    const mid = key(dustField('mid'))
    const desktop = key(dustField('desktop'))
    let shared = 0
    for (const [at, char] of desktop) {
      if (!mid.has(at)) continue
      shared += 1
      expect(mid.get(at)).toBe(char)
    }
    expect(shared).toBeGreaterThan(10)
  })
})

describe('poeira de dados: as máscaras', () => {
  it('nenhum dígito na caixa das linhas do texto (com folga): a elipse sozinha não cobre as pontas do H1', () => {
    for (const size of DUST_SIZE_IDS) {
      const layout = DUST_LAYOUTS[size]
      const field = dustField(size)
      for (const d of field.digits) {
        const inside = Math.abs(d.x - field.width / 2) <= layout.box.halfWidth && d.y >= layout.box.top && d.y <= layout.box.bottom
        expect(inside, `${size} (${d.x}, ${d.y})`).toBe(false)
      }
    }
    // A caixa cobre o H1 de cada faixa com pelo menos 24 px de folga dos lados (677 px no desktop, 527 no meio) e, no
    // celular, a janela inteira até 560 px de largura.
    expect(DUST_LAYOUTS.desktop.box.halfWidth).toBeGreaterThanOrEqual(677 / 2 + 24)
    expect(DUST_LAYOUTS.mid.box.halfWidth).toBeGreaterThanOrEqual(527 / 2 + 24)
    expect(DUST_LAYOUTS.phone.box.halfWidth).toBeGreaterThanOrEqual(280)
  })

  it('nenhum dígito dentro da elipse do texto nem a menos de 2,4 R do centro do planeta', () => {
    for (const size of DUST_SIZE_IDS) {
      const layout = DUST_LAYOUTS[size]
      const field = dustField(size)
      for (const d of field.digits) {
        const fromCenter = d.x - field.width / 2
        // A posição é arredondada para px inteiros: meio px de tolerância.
        const ex = fromCenter / layout.copy.rx
        const ey = (d.y - layout.copy.cy) / layout.copy.ry
        expect(ex * ex + ey * ey, `${size} texto (${d.x}, ${d.y})`).toBeGreaterThan(1)
        const nearest = Math.min(layout.planet.cyMax, Math.max(layout.planet.cyMin, d.y))
        expect(Math.hypot(fromCenter, d.y - nearest), `${size} planeta (${d.x}, ${d.y})`).toBeGreaterThan(layout.planet.clear)
        expect(inDustMask(layout, fromCenter, d.y)).toBe(false)
      }
    }
  })

  it('a elipse do texto tem 760 × 420 (340 × 380 no celular) e a folga do planeta é 2,4 R do maior planeta da faixa', () => {
    expect([DUST_LAYOUTS.desktop.copy.rx * 2, DUST_LAYOUTS.desktop.copy.ry * 2]).toEqual([760, 420])
    expect([DUST_LAYOUTS.mid.copy.rx * 2, DUST_LAYOUTS.mid.copy.ry * 2]).toEqual([760, 420])
    expect([DUST_LAYOUTS.phone.copy.rx * 2, DUST_LAYOUTS.phone.copy.ry * 2]).toEqual([340, 380])
    expect(DUST_LAYOUTS.desktop.planet.clear).toBeCloseTo(DUST.planetClearR * referenceSystem('desktop').R, 5)
    expect(DUST_LAYOUTS.mid.planet.clear).toBeCloseTo(DUST.planetClearR * referenceSystem('laptop').R, 5)
    // No celular o palco chega a 430 px (escala 1,10): R = 66 px; a folga cobre com sobra o planeta de 390.
    expect(DUST_LAYOUTS.phone.planet.clear).toBeGreaterThanOrEqual(DUST.planetClearR * referenceSystem('phone').R)
  })

  it('o planeta de cada largura de conferência cabe com folga dentro da área sem poeira', () => {
    // O centro do planeta no herói: o palco começa 24 px abaixo do botão (medido: 365 no celular, 414 e 463).
    const cases: [number, number, 'phone' | 'mid' | 'desktop'][] = [
      [360, 360, 'phone'],
      [390, 365, 'phone'],
      [430, 365, 'phone'],
      [768, 414.5, 'mid'],
      [1024, 414.5, 'mid'],
      [1280, 463, 'desktop'],
      [1440, 463, 'desktop'],
      [1920, 463, 'desktop'],
    ]
    for (const [width, stageTop, size] of cases) {
      expect(dustSizeFor(width)).toBe(size)
      const box = stageBox(width)
      const system = referenceSystem(box.size)
      const cy = stageTop + system.cy * box.scale
      const r = system.R * box.scale
      const field = dustField(size)
      for (const d of field.digits) {
        expect(Math.hypot(d.x - field.width / 2, d.y - cy), `${width} px (${d.x}, ${d.y})`).toBeGreaterThan(r * 1.9)
      }
    }
  })

  it('a ponta de fora de cada campo cobre a maior janela da faixa', () => {
    expect(DUST_LAYOUTS.phone.width).toBeGreaterThanOrEqual(DUST_LAYOUTS.mid.from)
    expect(DUST_LAYOUTS.mid.width).toBeGreaterThanOrEqual(DUST_LAYOUTS.desktop.from)
    expect(DUST_LAYOUTS.desktop.width).toBeGreaterThanOrEqual(1920)
    // Larguras em casas pares: o campo é simétrico em volta do meio do herói.
    for (const size of DUST_SIZE_IDS) expect((DUST_LAYOUTS[size].width / DUST.gridPx) % 2).toBe(0)
  })
})
