/**
 * Motor WebGL (docs/MIRA_SITE.md, seção 5.1). Frente HERO.
 *
 * - Contexto `webgl2` (sem ele, `webgl`): os shaders são GLSL ES 1.00, que rodam nos dois. `antialias: false`,
 *   `powerPreference: 'low-power'`, alfa pré-multiplicado e `failIfMajorPerformanceCaveat` (sem GPU de verdade, o
 *   Canvas 2D desenha melhor que o WebGL em software).
 * - `GL_POINTS` com pontos redondos no fragment shader; atributos de/para, tamanho, opacidade, atraso, semente, efeito e
 *   cor; a transformação inteira roda na GPU, ponto a ponto. A CPU só atualiza uniforms: um `drawArrays(POINTS)` por
 *   quadro (e, no nexo, um de triângulos para a camada das ligações, que se desenha do centro para fora e apaga).
 * - Shaders compilados com `KHR_parallel_shader_compile` quando houver (nenhuma tarefa longa na página).
 */
import { COLORS } from '../brand'
import { createCore } from './core'
import type { FrameState, Renderer } from './core'
import type { EngineOptions, ParticleEngine } from './engine'
import { F1, F3_NEXO, nexoLinks } from './formations'
import { STRIDE } from './plan'
import type { Plan } from './plan'
import { signalState } from './timeline'

/** Os três sinais do nexo vão na frente dos pontos, no mesmo buffer (efeito 5). */
const SIGNALS = 3
const FX_SIGNAL = 5
/** Opacidade da camada das ligações (tinta). */
const LINE_ALPHA = 0.2
const LINE_WIDTH_PX = 1

const POINTS_VS = `
precision highp float;
const vec2 HUB = vec2(${F3_NEXO.hub.x.toFixed(1)}, ${F3_NEXO.hub.y.toFixed(1)});
attribute vec4 aPos;
attribute vec4 aSize;
attribute vec4 aMix;
attribute vec2 aFx;
attribute vec3 aColor;
uniform float uProgress;
uniform float uSpan;
uniform float uTime;
uniform vec3 uFit;
uniform vec2 uView;
uniform float uDpr;
uniform vec4 uPointer;
uniform vec4 uRing;
uniform vec2 uDrift;
uniform vec3 uSpin;
uniform vec4 uFx;
uniform vec4 uSig0;
uniform vec4 uSig1;
uniform vec4 uSig2;
uniform vec3 uBlue;
uniform vec3 uGreen;
varying vec4 vColor;
varying float vRadius;
varying float vSize;

float bez(float a, float b, float s) { float u = 1.0 - s; return 3.0 * u * u * s * a + 3.0 * u * s * s * b + s * s * s; }
float bezSlope(float a, float b, float s) { float u = 1.0 - s; return 3.0 * u * u * a + 6.0 * u * s * (b - a) + 3.0 * s * s * (1.0 - b); }
float easeMorph(float x) {
  if (x <= 0.0) return 0.0;
  if (x >= 1.0) return 1.0;
  float s = x;
  for (int i = 0; i < 6; i++) {
    s = clamp(s - (bez(0.65, 0.35, s) - x) / max(bezSlope(0.65, 0.35, s), 0.0001), 0.0, 1.0);
  }
  return bez(0.0, 1.0, s);
}

void main() {
  vec2 pos;
  float radius;
  float alpha;
  vec3 color = aColor;
  if (aFx.x > 4.5) {
    vec4 s = aFx.y < 0.5 ? uSig0 : (aFx.y < 1.5 ? uSig1 : uSig2);
    pos = uFit.xy + s.xy * uFit.z;
    radius = 2.4;
    alpha = s.z;
    color = mix(uBlue, uGreen, s.w);
  } else {
    float t = uSpan > 0.0 ? clamp((uProgress - aMix.z) / uSpan, 0.0, 1.0) : step(aMix.z, uProgress);
    float e = easeMorph(t);
    vec2 d = aPos.zw - aPos.xy;
    float len = length(d);
    vec2 p = aPos.xy + d * e;
    if (len > 0.001) {
      float side = aMix.w < 0.5 ? -1.0 : 1.0;
      p += vec2(-d.y, d.x) / len * (0.15 * len * sin(3.14159265 * e) * side);
    }
    if (uSpin.z != 0.0) {
      vec2 q = p - uSpin.xy;
      float c = cos(uSpin.z);
      float sn = sin(uSpin.z);
      p = uSpin.xy + vec2(q.x * c - q.y * sn, q.x * sn + q.y * c);
    }
    radius = mix(aSize.x + aSize.y * uFit.z, aSize.z + aSize.w * uFit.z, e);
    alpha = mix(aMix.x, aMix.y, e);
    if (abs(aFx.x - 3.0) < 0.5) {
      p = HUB + (p - HUB) * (1.0 + (uFx.z - 1.0) * e);
    } else if (abs(aFx.x - 1.0) < 0.5) {
      alpha *= 0.35 + 0.65 * uFx.x;
      radius *= (0.75 + 0.25 * uFx.x) * (1.0 + 0.5 * uFx.w);
    } else if (abs(aFx.x - 2.0) < 0.5) {
      float k = (aFx.y - uFx.y) / 0.07;
      float g = exp(-k * k);
      color = mix(color, vec3(1.0), 0.45 * g);
      radius *= 1.0 + 0.3 * g;
    }
    pos = uFit.xy + p * uFit.z;
    float amp = mix(uDrift.x, uDrift.y, e);
    if (amp != 0.0) {
      float w1 = 6.2831853 / (6.0 + 4.0 * fract(aMix.w * 13.7));
      float w2 = 6.2831853 / (6.0 + 4.0 * fract(aMix.w * 29.3));
      float p1 = aMix.w * 43.1;
      float p2 = aMix.w * 71.7;
      pos += amp * vec2(sin(uTime * w1 + p1) - sin(p1), sin(uTime * w2 + p2) - sin(p2));
    }
  }
  vec2 v = pos - uPointer.xy;
  float dist = length(v);
  if (uPointer.z > 0.0 && dist < uPointer.w && dist > 0.001) {
    float f = 1.0 - dist / uPointer.w;
    pos += v / dist * uPointer.z * f * f;
  }
  if (uRing.w > 0.0) {
    vec2 rv = pos - uRing.xy;
    float rd = length(rv);
    if (rd > 0.001) {
      float k = (rd - uRing.z) / 14.0;
      pos += rv / rd * uRing.w * exp(-k * k);
    }
  }
  if (alpha < 0.003) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    gl_PointSize = 1.0;
    vColor = vec4(0.0);
    vRadius = 0.0;
    vSize = 1.0;
    return;
  }
  vSize = (2.0 * radius + 2.0) * uDpr;
  vRadius = radius * uDpr;
  vColor = vec4(color * alpha, alpha);
  gl_PointSize = vSize;
  gl_Position = vec4(pos.x / uView.x * 2.0 - 1.0, 1.0 - pos.y / uView.y * 2.0, 0.0, 1.0);
}
`

const POINTS_FS = `
precision mediump float;
varying vec4 vColor;
varying float vRadius;
varying float vSize;
void main() {
  float d = length(gl_PointCoord - vec2(0.5)) * vSize;
  float a = clamp(vRadius - d + 0.5, 0.0, 1.0);
  if (a <= 0.0) discard;
  gl_FragColor = vColor * a;
}
`

const LINES_VS = `
precision highp float;
attribute vec4 aSeg;
attribute vec3 aCorner;
uniform vec3 uFit;
uniform vec2 uView;
uniform float uReveal;
uniform float uHalf;
varying float vSide;
varying float vAlpha;
void main() {
  vec2 a = uFit.xy + aSeg.xy * uFit.z;
  vec2 b = uFit.xy + aSeg.zw * uFit.z;
  vec2 d = b - a;
  float len = max(length(d), 0.001);
  vec2 n = vec2(-d.y, d.x) / len;
  vec2 p = a + d * min(aCorner.x, uReveal) + n * aCorner.y * uHalf;
  vSide = aCorner.y * uHalf;
  vAlpha = aCorner.z;
  gl_Position = vec4(p.x / uView.x * 2.0 - 1.0, 1.0 - p.y / uView.y * 2.0, 0.0, 1.0);
}
`

const LINES_FS = `
precision mediump float;
uniform vec3 uColor;
uniform float uAlpha;
uniform float uWidth;
uniform float uDpr;
varying float vSide;
varying float vAlpha;
void main() {
  float cover = clamp((uWidth * 0.5 - abs(vSide)) * uDpr + 0.5, 0.0, 1.0);
  float a = uAlpha * vAlpha * cover;
  gl_FragColor = vec4(uColor * a, a);
}
`

const POINT_ATTRIBS = ['aPos', 'aSize', 'aMix', 'aFx', 'aColor'] as const
const POINT_LAYOUT: readonly (readonly [size: number, offset: number])[] = [
  [4, 0],
  [4, 4],
  [4, 8],
  [2, 12],
  [3, 14],
]
const LINE_ATTRIBS = ['aSeg', 'aCorner'] as const
const LINE_STRIDE = 7

const COMPLETION_STATUS_KHR = 0x91b1

const rgb = (hex: string): [number, number, number] => {
  const v = Number.parseInt(hex.slice(1), 16)
  return [((v >> 16) & 255) / 255, ((v >> 8) & 255) / 255, (v & 255) / 255]
}

/** A camada das ligações do nexo: um quadrilátero fino por ligação (6 vértices), do centro para fora. */
function lineVertices(): Float32Array {
  const corners = [
    [0, -1],
    [1, -1],
    [1, 1],
    [0, -1],
    [1, 1],
    [0, 1],
  ]
  const links = nexoLinks()
  const out = new Float32Array(links.length * corners.length * LINE_STRIDE)
  let o = 0
  for (const link of links) {
    for (const [along, side] of corners) {
      out.set([link.from.x, link.from.y, link.to.x, link.to.y, along, side, link.soon ? 0.45 : 1], o)
      o += LINE_STRIDE
    }
  }
  return out
}

export function createWebglRenderer(canvas: HTMLCanvasElement): Renderer | null {
  const attrs: WebGLContextAttributes = {
    alpha: true,
    antialias: false,
    depth: false,
    stencil: false,
    premultipliedAlpha: true,
    preserveDrawingBuffer: false,
    powerPreference: 'low-power',
    failIfMajorPerformanceCaveat: true,
  }
  let gl: WebGLRenderingContext | null = null
  try {
    gl = (canvas.getContext('webgl2', attrs) ?? canvas.getContext('webgl', attrs)) as WebGLRenderingContext | null
  } catch {
    gl = null
  }
  if (!gl) return null
  const g = gl
  const loseExt = g.getExtension('WEBGL_lose_context')
  const range = g.getParameter(g.ALIASED_POINT_SIZE_RANGE) as Float32Array | null
  // O maior ponto (a luz da antena com o clarão) passa de 30 px CSS: sem esse tamanho, fica o Canvas 2D.
  if (!range || range[1] < 64) {
    loseExt?.loseContext()
    return null
  }

  let destroyed = false
  let lost = false
  let lostCallback: (() => void) | null = null
  const onContextLost = () => {
    if (destroyed) return
    lost = true
    lostCallback?.()
  }
  canvas.addEventListener('webglcontextlost', onContextLost)

  const parallel = g.getExtension('KHR_parallel_shader_compile')
  const shaders: WebGLShader[] = []
  const compile = (type: number, source: string) => {
    const s = g.createShader(type)
    if (!s) throw new Error('shader')
    g.shaderSource(s, source)
    g.compileShader(s)
    shaders.push(s)
    return s
  }
  const link = (vs: string, fs: string, attribs: readonly string[]) => {
    const p = g.createProgram()
    if (!p) throw new Error('program')
    g.attachShader(p, compile(g.VERTEX_SHADER, vs))
    g.attachShader(p, compile(g.FRAGMENT_SHADER, fs))
    attribs.forEach((name, i) => g.bindAttribLocation(p, i, name))
    g.linkProgram(p)
    return p
  }

  let points: WebGLProgram
  let lines: WebGLProgram
  try {
    points = link(POINTS_VS, POINTS_FS, POINT_ATTRIBS)
    lines = link(LINES_VS, LINES_FS, LINE_ATTRIBS)
  } catch {
    loseExt?.loseContext()
    return null
  }

  const pointBuffer = g.createBuffer()
  const lineBuffer = g.createBuffer()
  const lineData = lineVertices()
  const lineCount = lineData.length / LINE_STRIDE
  let u: Record<string, WebGLUniformLocation | null> = {}
  let l: Record<string, WebGLUniformLocation | null> = {}
  let ready = false
  let pending: Plan | null = null
  let count = 0
  let width = 0
  let height = 0
  let dpr = 1

  const uniforms = (program: WebGLProgram, names: readonly string[]) =>
    Object.fromEntries(names.map((n) => [n, g.getUniformLocation(program, n)]))

  const send = (plan: Plan) => {
    const data = new Float32Array((SIGNALS + plan.n) * STRIDE)
    for (let k = 0; k < SIGNALS; k += 1) {
      data[k * STRIDE + 12] = FX_SIGNAL
      data[k * STRIDE + 13] = k
    }
    data.set(plan.data, SIGNALS * STRIDE)
    g.bindBuffer(g.ARRAY_BUFFER, pointBuffer)
    g.bufferData(g.ARRAY_BUFFER, data, g.DYNAMIC_DRAW)
    count = SIGNALS + plan.n
  }

  const setup = () => {
    u = uniforms(points, [
      'uProgress',
      'uSpan',
      'uTime',
      'uFit',
      'uView',
      'uDpr',
      'uPointer',
      'uRing',
      'uDrift',
      'uSpin',
      'uFx',
      'uSig0',
      'uSig1',
      'uSig2',
      'uBlue',
      'uGreen',
    ])
    l = uniforms(lines, ['uFit', 'uView', 'uReveal', 'uHalf', 'uColor', 'uAlpha', 'uWidth', 'uDpr'])
    g.useProgram(points)
    g.uniform3f(u.uBlue, ...rgb(COLORS.blue))
    g.uniform3f(u.uGreen, ...rgb(COLORS.green))
    g.useProgram(lines)
    g.uniform3f(l.uColor, ...rgb(COLORS.ink))
    g.bindBuffer(g.ARRAY_BUFFER, lineBuffer)
    g.bufferData(g.ARRAY_BUFFER, lineData, g.STATIC_DRAW)
    g.disable(g.DEPTH_TEST)
    g.enable(g.BLEND)
    g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA)
    ready = true
    if (pending) send(pending)
    pending = null
  }

  const bindPoints = () => {
    g.useProgram(points)
    g.bindBuffer(g.ARRAY_BUFFER, pointBuffer)
    POINT_LAYOUT.forEach(([size, offset], i) => {
      g.enableVertexAttribArray(i)
      g.vertexAttribPointer(i, size, g.FLOAT, false, STRIDE * 4, offset * 4)
    })
  }

  const bindLines = () => {
    g.useProgram(lines)
    g.bindBuffer(g.ARRAY_BUFFER, lineBuffer)
    g.enableVertexAttribArray(0)
    g.vertexAttribPointer(0, 4, g.FLOAT, false, LINE_STRIDE * 4, 0)
    g.enableVertexAttribArray(1)
    g.vertexAttribPointer(1, 3, g.FLOAT, false, LINE_STRIDE * 4, 16)
    for (let i = 2; i < POINT_ATTRIBS.length; i += 1) g.disableVertexAttribArray(i)
  }

  const renderer: Renderer = {
    kind: 'webgl',
    prepare() {
      return new Promise<void>((resolve, reject) => {
        const poll = () => {
          if (destroyed || lost) {
            reject(new Error('webgl: contexto perdido'))
            return
          }
          if (parallel && !(g.getProgramParameter(points, COMPLETION_STATUS_KHR) && g.getProgramParameter(lines, COMPLETION_STATUS_KHR))) {
            requestAnimationFrame(poll)
            return
          }
          if (!g.getProgramParameter(points, g.LINK_STATUS) || !g.getProgramParameter(lines, g.LINK_STATUS)) {
            reject(new Error('webgl: shaders não ligaram'))
            return
          }
          setup()
          resolve()
        }
        poll()
      })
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
    upload(plan) {
      if (ready) send(plan)
      else pending = plan
    },
    draw(frame: FrameState) {
      if (!ready || destroyed || lost || width === 0) return
      const { effects, fit } = frame
      g.viewport(0, 0, canvas.width, canvas.height)
      g.clearColor(0, 0, 0, 0)
      g.clear(g.COLOR_BUFFER_BIT)

      if (effects.lineAlpha > 0.003 && effects.lineReveal > 0) {
        bindLines()
        g.uniform3f(l.uFit, fit.left, fit.top, fit.scale)
        g.uniform2f(l.uView, width, height)
        g.uniform1f(l.uReveal, effects.lineReveal)
        g.uniform1f(l.uHalf, LINE_WIDTH_PX / 2 + 1 / dpr)
        g.uniform1f(l.uAlpha, LINE_ALPHA * effects.lineAlpha)
        g.uniform1f(l.uWidth, LINE_WIDTH_PX)
        g.uniform1f(l.uDpr, dpr)
        g.drawArrays(g.TRIANGLES, 0, lineCount)
      }

      bindPoints()
      const plan = frame.plan
      g.uniform1f(u.uProgress, frame.progress)
      g.uniform1f(u.uSpan, 1 - plan.maxDelay)
      g.uniform1f(u.uTime, frame.timeS)
      g.uniform3f(u.uFit, fit.left, fit.top, fit.scale)
      g.uniform2f(u.uView, width, height)
      g.uniform1f(u.uDpr, dpr)
      g.uniform4f(u.uPointer, frame.pointer.x, frame.pointer.y, frame.pointer.push, frame.pointer.radius)
      g.uniform4f(u.uRing, frame.ring.x, frame.ring.y, frame.ring.radius, frame.ring.push)
      g.uniform2f(u.uDrift, effects.drift[0], effects.drift[1])
      g.uniform3f(u.uSpin, F1.spinCenter.x, F1.spinCenter.y, effects.spin)
      g.uniform4f(u.uFx, effects.lamp, effects.shimmer, effects.hubScale, effects.lampPulse)
      const sigs = [u.uSig0, u.uSig1, u.uSig2]
      for (let k = 0; k < SIGNALS; k += 1) {
        const s = effects.signals[k]
        if (s) {
          const st = signalState(s)
          g.uniform4f(sigs[k], st.x, st.y, st.alpha, st.green)
        } else {
          g.uniform4f(sigs[k], 0, 0, 0, 0)
        }
      }
      g.drawArrays(g.POINTS, 0, count)
    },
    destroy() {
      if (destroyed) return
      destroyed = true
      canvas.removeEventListener('webglcontextlost', onContextLost)
      if (!lost) {
        g.deleteBuffer(pointBuffer)
        g.deleteBuffer(lineBuffer)
        g.deleteProgram(points)
        g.deleteProgram(lines)
        for (const s of shaders) g.deleteShader(s)
      }
      // Devolve a GPU agora, sem esperar o coletor de lixo.
      loseExt?.loseContext()
    },
    onLost(callback) {
      lostCallback = callback
    },
  }
  return renderer
}

export function createWebglEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null {
  const renderer = createWebglRenderer(canvas)
  return renderer ? createCore(canvas, renderer, options) : null
}
