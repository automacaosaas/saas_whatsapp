/**
 * Motor WebGL (spec v2, 1.7).
 *
 * - Contexto `webgl2` (sem ele, `webgl`): os shaders são GLSL ES 1.00, que rodam nos dois. `antialias: false`,
 *   `powerPreference: 'low-power'`, alfa pré-multiplicado e `failIfMajorPerformanceCaveat` (sem GPU de verdade, o
 *   Canvas 2D desenha melhor que o WebGL em software).
 * - `GL_POINTS`: cada partícula é um sprite. Enquanto é dígito, o fragmento lê um atlas de duas casas ("0" e "1",
 *   desenhado uma vez num canvas 2D: particles/glyphs.ts); o número `glyph` (1 → 0) de cada partícula mistura o dígito
 *   com o disco em que ele se desfaz. A transformação inteira roda na GPU, partícula a partícula; a CPU só atualiza
 *   três uniforms por quadro: um `drawArrays(POINTS)`.
 * - Shaders compilados com `KHR_parallel_shader_compile` quando houver (nenhuma tarefa longa na página).
 * - No fim, os recursos da GPU são apagados e o contexto é devolvido (ver `destroy`).
 *
 * A conta do vertex shader é a de `particleState` (plan.ts), que o Canvas 2D usa e os testes conferem.
 */
import { PARTICLES } from '../hero/config'
import { createCore } from './core'
import type { FrameState, Renderer } from './core'
import type { EngineOptions, ParticleEngine } from './engine'
import { glyphAtlas } from './glyphs'
import { ARC, EASE_ITERATIONS } from './motion'
import { STRIDE } from './plan'
import type { Plan } from './plan'

const f = (value: number) => (Number.isInteger(value) ? value.toFixed(1) : String(value))

const POINTS_VS = `
precision highp float;
attribute vec4 aPos;
attribute vec4 aSize;
attribute vec4 aMix;
attribute vec4 aTint;
uniform float uProgress;
uniform float uSpan;
uniform float uTime;
uniform float uScale;
uniform float uDpr;
uniform vec2 uView;
varying vec4 vColor;
varying vec4 vShape;

float bez(float a, float b, float s) { float u = 1.0 - s; return 3.0 * u * u * s * a + 3.0 * u * s * s * b + s * s * s; }
float bezSlope(float a, float b, float s) { float u = 1.0 - s; return 3.0 * u * u * a + 6.0 * u * s * (b - a) + 3.0 * s * s * (1.0 - b); }
float easeMorph(float x) {
  if (x <= 0.0) return 0.0;
  if (x >= 1.0) return 1.0;
  float s = x;
  for (int i = 0; i < ${EASE_ITERATIONS}; i++) {
    s = clamp(s - (bez(0.65, 0.35, s) - x) / max(bezSlope(0.65, 0.35, s), 0.0001), 0.0, 1.0);
  }
  return bez(0.0, 1.0, s);
}

void main() {
  float t = uSpan > 0.0 ? clamp((uProgress - aMix.z) / uSpan, 0.0, 1.0) : step(aMix.z, uProgress);
  float e = easeMorph(t);
  float still = 1.0 - e;
  float seed = aMix.w;
  vec2 d = aPos.zw - aPos.xy;
  float len = length(d);
  vec2 p = aPos.xy + d * e;
  if (len > 0.001) {
    float side = seed < 0.5 ? -1.0 : 1.0;
    p += vec2(-d.y, d.x) / len * (${f(ARC)} * len * sin(3.14159265 * e) * side);
  }
  vec2 pos = p * uScale;
  float amp = ${f(PARTICLES.driftPx)} * still * smoothstep(${f(PARTICLES.driftRampS[0])}, ${f(PARTICLES.driftRampS[1])}, uTime);
  if (amp > 0.0) {
    float w1 = 6.2831853 / (1.6 + fract(seed * 13.7));
    float w2 = 6.2831853 / (1.6 + fract(seed * 29.3));
    float p1 = seed * 43.1;
    float p2 = seed * 71.7;
    pos += amp * vec2(sin(uTime * w1 + p1) - sin(p1), sin(uTime * w2 + p2) - sin(p2));
  }
  float w3 = 6.2831853 / (0.9 + fract(seed * 7.3));
  float twinkle = ${f(PARTICLES.twinkle[1])} - ${f((PARTICLES.twinkle[1] - PARTICLES.twinkle[0]) * 0.5)} * (1.0 - cos(uTime * w3));
  float radius = mix(aSize.x, aSize.y + aSize.z * uScale, aSize.w < 0.0 ? e * e * e : e);
  float alpha = mix(aMix.x, aMix.y, e) * (1.0 - (1.0 - twinkle) * still);
  float glyph = aSize.w < 0.0 ? 0.0 : clamp(1.0 - t / ${f(PARTICLES.glyphFadeUntil)}, 0.0, 1.0);
  float digit = aSize.w;
  if (aTint.x >= 0.0 && uTime >= aTint.x) digit = 1.0 - digit;
  if (alpha < 0.003) {
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    gl_PointSize = 1.0;
    vColor = vec4(0.0);
    vShape = vec4(0.0, 1.0, 0.0, 0.0);
    return;
  }
  float size = (glyph > 0.0 ? max(${f(PARTICLES.glyphCellPx)}, 2.0 * radius + 2.0) : 2.0 * radius + 2.0) * uDpr;
  vShape = vec4(radius * uDpr, size, glyph, digit);
  vColor = vec4(aTint.yzw * alpha, alpha);
  gl_PointSize = size;
  gl_Position = vec4(pos.x / uView.x * 2.0 - 1.0, 1.0 - pos.y / uView.y * 2.0, 0.0, 1.0);
}
`

const POINTS_FS = `
precision mediump float;
uniform sampler2D uAtlas;
uniform float uCell;
varying vec4 vColor;
varying vec4 vShape;
void main() {
  vec2 c = (gl_PointCoord - vec2(0.5)) * vShape.y;
  float a = clamp(vShape.x - length(c) + 0.5, 0.0, 1.0);
  if (vShape.z > 0.0) {
    vec2 uv = c / uCell + vec2(0.5);
    float ink = 0.0;
    if (uv.x > 0.0 && uv.x < 1.0 && uv.y > 0.0 && uv.y < 1.0) ink = texture2D(uAtlas, vec2((uv.x + vShape.w) * 0.5, uv.y)).a;
    a = mix(a, ink, vShape.z);
  }
  if (a <= 0.0) discard;
  gl_FragColor = vColor * a;
}
`

const ATTRIBS = ['aPos', 'aSize', 'aMix', 'aTint'] as const
const UNIFORMS = ['uProgress', 'uSpan', 'uTime', 'uScale', 'uDpr', 'uView', 'uAtlas', 'uCell'] as const

const COMPLETION_STATUS_KHR = 0x91b1

/** O maior sprite é a luz no fim (0,2 R de raio: até 44 px de CSS de diâmetro, vezes o dpr). */
const MIN_POINT_SIZE = 96

/** A GPU ainda está acordada se o último quadro saiu há menos que isto (ms). */
const AWAKE_MS = 120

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
  const range = g.getParameter(g.ALIASED_POINT_SIZE_RANGE) as Float32Array | null
  if (!range || range[1] < MIN_POINT_SIZE) return null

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

  let program: WebGLProgram
  try {
    const p = g.createProgram()
    if (!p) throw new Error('program')
    g.attachShader(p, compile(g.VERTEX_SHADER, POINTS_VS))
    g.attachShader(p, compile(g.FRAGMENT_SHADER, POINTS_FS))
    ATTRIBS.forEach((name, i) => g.bindAttribLocation(p, i, name))
    g.linkProgram(p)
    program = p
  } catch {
    return null
  }

  const buffer = g.createBuffer()
  const texture = g.createTexture()
  let u: Partial<Record<(typeof UNIFORMS)[number], WebGLUniformLocation | null>> = {}
  let ready = false
  let pending: Plan | null = null
  let count = 0
  let width = 0
  let height = 0
  let dpr = 1
  let atlasDpr = 0
  let lastDraw = Number.NEGATIVE_INFINITY

  const send = (plan: Plan) => {
    g.bindBuffer(g.ARRAY_BUFFER, buffer)
    g.bufferData(g.ARRAY_BUFFER, plan.data, g.STATIC_DRAW)
    count = plan.n
  }

  /** O atlas dos dois dígitos, na resolução do aparelho (refeito se o dpr mudar). */
  const atlas = () => {
    if (atlasDpr === dpr) return
    const image = glyphAtlas(canvas.ownerDocument, dpr)
    if (!image) return
    atlasDpr = dpr
    g.bindTexture(g.TEXTURE_2D, texture)
    g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, 1)
    g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, image)
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR)
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MAG_FILTER, g.LINEAR)
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE)
    g.texParameteri(g.TEXTURE_2D, g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE)
  }

  const setup = () => {
    u = Object.fromEntries(UNIFORMS.map((name) => [name, g.getUniformLocation(program, name)]))
    g.useProgram(program)
    g.uniform1i(u.uAtlas ?? null, 0)
    g.disable(g.DEPTH_TEST)
    g.enable(g.BLEND)
    g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA)
    ready = true
    if (pending) send(pending)
    pending = null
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
          if (parallel && !g.getProgramParameter(program, COMPLETION_STATUS_KHR)) {
            requestAnimationFrame(poll)
            return
          }
          if (!g.getProgramParameter(program, g.LINK_STATUS)) {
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
      atlas()
      g.viewport(0, 0, canvas.width, canvas.height)
      g.clearColor(0, 0, 0, 0)
      g.clear(g.COLOR_BUFFER_BIT)
      g.useProgram(program)
      g.activeTexture(g.TEXTURE0)
      g.bindTexture(g.TEXTURE_2D, texture)
      g.bindBuffer(g.ARRAY_BUFFER, buffer)
      for (let i = 0; i < ATTRIBS.length; i += 1) {
        g.enableVertexAttribArray(i)
        g.vertexAttribPointer(i, 4, g.FLOAT, false, STRIDE * 4, i * 16)
      }
      g.uniform1f(u.uProgress ?? null, frame.progress)
      g.uniform1f(u.uSpan ?? null, 1 - frame.plan.maxDelay)
      g.uniform1f(u.uTime ?? null, frame.timeS)
      g.uniform1f(u.uScale ?? null, frame.scale)
      g.uniform1f(u.uDpr ?? null, dpr)
      g.uniform1f(u.uCell ?? null, PARTICLES.glyphCellPx * dpr)
      g.uniform2f(u.uView ?? null, width, height)
      g.drawArrays(g.POINTS, 0, count)
      lastDraw = performance.now()
    },
    destroy() {
      if (destroyed) return
      destroyed = true
      canvas.removeEventListener('webglcontextlost', onContextLost)
      if (!lost) {
        g.deleteBuffer(buffer)
        g.deleteTexture(texture)
        g.deleteProgram(program)
        for (const s of shaders) g.deleteShader(s)
      }
      // Devolve a GPU agora, sem esperar o coletor de lixo, mas só se ela está acordada (acabou de desenhar: é o
      // caminho normal, o miolo desliga logo depois do último quadro). Num contexto parado há mais tempo, perder o
      // contexto é uma chamada síncrona que espera a GPU acordar (até meio segundo de página travada, medido): aí o
      // contexto, já vazio, fica para o coletor de lixo.
      if (performance.now() - lastDraw < AWAKE_MS) g.getExtension('WEBGL_lose_context')?.loseContext()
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
