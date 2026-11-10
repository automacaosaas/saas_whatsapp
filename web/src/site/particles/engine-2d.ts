/**
 * Motor Canvas 2D, a primeira queda (docs/MIRA_SITE.md, seção 5.1): até 600 pontos (360 no celular), conta na CPU
 * (a mesma do shader, em motion.ts) e desenha com sprites de ponto pré-desenhados por cor (`drawImage`). Mesma linha
 * do tempo e mesmos alvos do WebGL (o miolo é o mesmo, core.ts). Frente HERO.
 */
import { COLORS, PARTICLE_CLASSES } from '../brand'
import { PARTICLES } from '../hero/config'
import { createCore } from './core'
import type { FrameState, Renderer } from './core'
import type { EngineOptions, ParticleEngine } from './engine'
import { F1, F3_NEXO, FX, nexoLinks } from './formations'
import { CURVE, easeMorph, fract, pointerPush, ringPush } from './motion'
import { LAMP_DIM, O, STRIDE } from './plan'
import type { Plan } from './plan'
import { signalState } from './timeline'

const SPRITE = 64
const SPRITE_R = 30

function sprite(color: string): HTMLCanvasElement {
  const c = document.createElement('canvas')
  c.width = SPRITE
  c.height = SPRITE
  const ctx = c.getContext('2d')
  if (ctx) {
    ctx.fillStyle = color
    ctx.beginPath()
    ctx.arc(SPRITE / 2, SPRITE / 2, SPRITE_R, 0, Math.PI * 2)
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
  // Os sprites desenhados num canvas pequeno; no `prepare`, viram ImageBitmap (já na GPU): cada `drawImage` de um
  // canvas pequeno pode subir a imagem de novo, e são centenas por quadro. Sem createImageBitmap, ficam os canvas.
  let sprites: CanvasImageSource[] = PARTICLE_CLASSES.map((k) => sprite(k.color))
  let white: CanvasImageSource = sprite(COLORS.white)
  const links = nexoLinks()
  let plan: Plan | null = null
  let width = 0
  let height = 0
  let dpr = 1

  return {
    kind: 'canvas2d',
    async prepare() {
      if (typeof createImageBitmap !== 'function') return
      try {
        const [bitmaps, glow] = await Promise.all([Promise.all(sprites.map((s) => createImageBitmap(s as HTMLCanvasElement))), createImageBitmap(white as HTMLCanvasElement)])
        sprites = bitmaps
        white = glow
      } catch {
        // Fica com os canvas (funciona igual, só mais devagar).
      }
    },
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
      const { effects, fit, pointer, ring } = frame
      c.setTransform(dpr, 0, 0, dpr, 0, 0)
      c.clearRect(0, 0, width, height)

      if (effects.lineAlpha > 0.003 && effects.lineReveal > 0) {
        c.lineWidth = 1
        c.strokeStyle = COLORS.ink
        for (const link of links) {
          const ax = fit.left + link.from.x * fit.scale
          const ay = fit.top + link.from.y * fit.scale
          const bx = fit.left + link.to.x * fit.scale
          const by = fit.top + link.to.y * fit.scale
          c.globalAlpha = 0.2 * effects.lineAlpha * (link.soon ? 0.45 : 1)
          c.beginPath()
          c.moveTo(ax, ay)
          c.lineTo(ax + (bx - ax) * effects.lineReveal, ay + (by - ay) * effects.lineReveal)
          c.stroke()
        }
      }

      const d = plan.data
      const span = 1 - plan.maxDelay
      const cos = Math.cos(effects.spin)
      const sin = Math.sin(effects.spin)
      const scale = SPRITE / 2 / SPRITE_R
      for (let i = 0; i < plan.n; i += 1) {
        const o = i * STRIDE
        const t = span > 0 ? Math.min(1, Math.max(0, (frame.progress - d[o + O.delay]) / span)) : frame.progress >= d[o + O.delay] ? 1 : 0
        const e = easeMorph(t)
        let a = d[o + O.alphaFrom] + (d[o + O.alphaTo] - d[o + O.alphaFrom]) * e
        if (a < 0.003) continue
        const fromX = d[o + O.fromX]
        const fromY = d[o + O.fromY]
        const dx = d[o + O.toX] - fromX
        const dy = d[o + O.toY] - fromY
        const len = Math.hypot(dx, dy)
        let x = fromX + dx * e
        let y = fromY + dy * e
        const seed = d[o + O.seed]
        if (len > 1e-3) {
          const bend = CURVE * len * Math.sin(Math.PI * e) * (seed < 0.5 ? -1 : 1)
          x += (-dy / len) * bend
          y += (dx / len) * bend
        }
        if (effects.spin !== 0) {
          const qx = x - F1.spinCenter.x
          const qy = y - F1.spinCenter.y
          x = F1.spinCenter.x + qx * cos - qy * sin
          y = F1.spinCenter.y + qx * sin + qy * cos
        }
        let r =
          d[o + O.sizeFromPx] + d[o + O.sizeFromU] * fit.scale +
          (d[o + O.sizeToPx] + d[o + O.sizeToU] * fit.scale - d[o + O.sizeFromPx] - d[o + O.sizeFromU] * fit.scale) * e
        const fx = d[o + O.fx]
        let glow = 0
        if (fx === FX.hub) {
          const k = 1 + (effects.hubScale - 1) * e
          x = F3_NEXO.hub.x + (x - F3_NEXO.hub.x) * k
          y = F3_NEXO.hub.y + (y - F3_NEXO.hub.y) * k
        } else if (fx === FX.lamp) {
          a *= LAMP_DIM.alpha + (1 - LAMP_DIM.alpha) * effects.lamp
          r *= (LAMP_DIM.size + (1 - LAMP_DIM.size) * effects.lamp) * (1 + 0.5 * effects.lampPulse)
        } else if (fx === FX.awning) {
          const k = (d[o + O.fxParam] - effects.shimmer) / 0.07
          glow = Math.exp(-k * k)
          r *= 1 + 0.3 * glow
        }
        let px = fit.left + x * fit.scale
        let py = fit.top + y * fit.scale
        const amp = effects.drift[0] + (effects.drift[1] - effects.drift[0]) * e
        if (amp !== 0) {
          const w1 = (2 * Math.PI) / (6 + 4 * fract(seed * 13.7))
          const w2 = (2 * Math.PI) / (6 + 4 * fract(seed * 29.3))
          const p1 = seed * 43.1
          const p2 = seed * 71.7
          px += amp * (Math.sin(frame.timeS * w1 + p1) - Math.sin(p1))
          py += amp * (Math.sin(frame.timeS * w2 + p2) - Math.sin(p2))
        }
        const vx = px - pointer.x
        const vy = py - pointer.y
        const dist = Math.hypot(vx, vy)
        const push = pointerPush(dist, pointer.radius, pointer.push)
        if (push > 0 && dist > 1e-3) {
          px += (vx / dist) * push
          py += (vy / dist) * push
        }
        if (ring.push > 0) {
          const rx = px - ring.x
          const ry = py - ring.y
          const rd = Math.hypot(rx, ry)
          const rp = ringPush(rd, ring.radius, ring.push)
          if (rd > 1e-3) {
            px += (rx / rd) * rp
            py += (ry / rd) * rp
          }
        }
        const size = r * scale
        c.globalAlpha = Math.min(1, a)
        c.drawImage(sprites[plan.cls[i]], px - size, py - size, size * 2, size * 2)
        if (glow > 0.02) {
          c.globalAlpha = Math.min(1, a) * 0.45 * glow
          c.drawImage(white, px - size, py - size, size * 2, size * 2)
        }
      }

      for (const s of effects.signals) {
        const st = signalState(s)
        if (st.alpha <= 0) continue
        const size = 2.4 * scale
        c.globalAlpha = st.alpha
        c.drawImage(sprites[st.green ? 2 : 1], fit.left + st.x * fit.scale - size, fit.top + st.y * fit.scale - size, size * 2, size * 2)
      }
      c.globalAlpha = 1
    },
    destroy() {
      plan = null
      // Libera a memória do canvas (e dos sprites já na GPU) na hora.
      for (const s of [...sprites, white]) if (typeof ImageBitmap !== 'undefined' && s instanceof ImageBitmap) s.close()
      canvas.width = 1
      canvas.height = 1
    },
    onLost() {
      // O Canvas 2D não perde o contexto.
    },
  }
}

export function createCanvas2dEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null {
  const renderer = createCanvas2dRenderer(canvas)
  if (!renderer) return null
  const narrow = (canvas.clientWidth || 0) < 640
  const cap = narrow ? PARTICLES.canvas2dCap.phone : PARTICLES.canvas2dCap.desktop
  return createCore(canvas, renderer, { ...options, maxCount: cap })
}
