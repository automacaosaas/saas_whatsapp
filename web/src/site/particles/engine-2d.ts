/**
 * Motor Canvas 2D (spec v2, 1.7): o do celular (abaixo de 768 px) e a queda sem WebGL. A conta é feita na CPU
 * (`particleState`, a mesma do shader) e cada partícula é desenhada com sprites prontos (`drawImage`): os dois dígitos
 * e o ponto, por cor. Os dígitos são desenhados uma vez com `fillText` (particles/glyphs.ts). Mesma linha do tempo e
 * mesmos alvos do WebGL (o miolo é o mesmo, core.ts).
 */
import { PARTICLE_CLASSES } from '../brand'
import { PARTICLES } from '../hero/config'
import { createCore } from './core'
import type { FrameState, Renderer } from './core'
import type { EngineOptions, ParticleEngine } from './engine'
import { glyphAtlas } from './glyphs'
import { particleState } from './plan'
import type { ParticleState, Plan } from './plan'

const DOT = 64
const DOT_R = 30

function dotSprite(doc: Document, color: string): HTMLCanvasElement {
  const c = doc.createElement('canvas')
  c.width = DOT
  c.height = DOT
  const ctx = c.getContext('2d')
  if (ctx) {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.arc(DOT / 2, DOT / 2, DOT_R, 0, Math.PI * 2)
    ctx.fill()
  }
  return c
}

export function createCanvas2dRenderer(canvas: HTMLCanvasElement): Renderer | null {
  let ctx: CanvasRenderingContext2D | null = null
  try {
    ctx = canvas.getContext('2d')
  } catch {
    ctx = null
  }
  if (!ctx) return null
  const c = ctx
  const doc = canvas.ownerDocument
  const dots = PARTICLE_CLASSES.map((k) => dotSprite(doc, k.color))
  /** Um atlas de dígitos por cor, na resolução do aparelho (feito no primeiro quadro; refeito se o dpr mudar). */
  let atlases: (HTMLCanvasElement | null)[] = []
  let atlasDpr = 0
  let plan: Plan | null = null
  let width = 0
  let height = 0
  let dpr = 1
  const state: ParticleState = { x: 0, y: 0, radius: 0, alpha: 0, glyph: 0, digit: 0 }

  return {
    kind: 'canvas2d',
    prepare: () => Promise.resolve(),
    resize(w, h, ratio) {
      width = w
      height = h
      dpr = ratio
      const bw = Math.max(1, Math.round(w * ratio))
      const bh = Math.max(1, Math.round(h * ratio))
      if (canvas.width !== bw) canvas.width = bw
      if (canvas.height !== bh) canvas.height = bh
    },
    upload(p) {
      plan = p
    },
    draw(frame: FrameState) {
      if (!plan || width === 0) return
      if (atlasDpr !== dpr) {
        atlases = PARTICLE_CLASSES.map((k) => glyphAtlas(doc, dpr, k.color))
        atlasDpr = dpr
      }
      c.setTransform(dpr, 0, 0, dpr, 0, 0)
      c.clearRect(0, 0, width, height)
      const cell = PARTICLES.glyphCellPx
      const source = Math.round(cell * dpr)
      const dotScale = DOT / 2 / DOT_R
      for (let i = 0; i < plan.n; i += 1) {
        const s = particleState(plan, i, frame.progress, frame.timeS, frame.scale, state)
        if (s.alpha < 0.003) continue
        const cls = plan.cls[i]
        const alpha = Math.min(1, s.alpha)
        const atlas = atlases[cls]
        if (s.glyph > 0 && atlas) {
          c.globalAlpha = alpha * s.glyph
          c.drawImage(atlas, (s.digit >= 0.5 ? 1 : 0) * source, 0, source, source, s.x - cell / 2, s.y - cell / 2, cell, cell)
        }
        if (s.glyph < 1) {
          const size = s.radius * dotScale
          c.globalAlpha = alpha * (1 - s.glyph)
          c.drawImage(dots[cls], s.x - size, s.y - size, size * 2, size * 2)
        }
      }
      c.globalAlpha = 1
    },
    destroy() {
      // Solta o plano e os sprites. O canvas fica como está (invisível) até o realce do herói tirá-lo da página:
      // redimensionar um canvas parado há algum tempo pode esperar a GPU acordar (ver engine-webgl.ts).
      plan = null
      atlases = []
    },
    onLost() {
      // O Canvas 2D não perde o contexto.
    },
  }
}

export function createCanvas2dEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null {
  const renderer = createCanvas2dRenderer(canvas)
  return renderer ? createCore(canvas, renderer, options) : null
}
