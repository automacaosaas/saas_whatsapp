/**
 * O motor de partículas do herói (docs/MIRA_SITE.md, seção 5; anexo A.3.3). Carregado sob demanda, depois da primeira
 * pintura (o realce `hero/heroClient.ts` importa este módulo no `requestIdleCallback`). Frente HERO.
 *
 * `createEngine` tenta WebGL (o contexto `webgl2` e, sem ele, `webgl`; os mesmos shaders GLSL ES 1.00 rodam nos dois),
 * depois Canvas 2D; sem os dois, `null` (o palco fica com o SVG parado). A perda do contexto (`webglcontextlost`) também
 * cai para o SVG, pelo `onLost`.
 */
import type { StepId } from '../hero/config'
import { createCanvas2dEngine } from './engine-2d'
import { createWebglEngine } from './engine-webgl'

export interface EngineOptions {
  /** Quantidade de pontos (hero/config.ts, conforme o aparelho). */
  count: number
  /** devicePixelRatio já limitado (2; 1,5 no aparelho fraco). */
  dpr: number
  seed: number
  /**
   * Um ponto a cada `stride` índices (o aparelho fraco usa 2: metade dos pontos, e todos os do cartaz continuam lá).
   * Padrão 1.
   */
  stride?: number
  /**
   * `canvas2d` pula o WebGL. No celular, abrir um contexto WebGL trava a página por dezenas a centenas de ms (o
   * driver da GPU sobe na hora), mais do que o desenho dos ~360 pontos custa no Canvas 2D: o herói usa o 2D ali.
   * Padrão `webgl` (com o 2D como queda).
   */
  prefer?: 'webgl' | 'canvas2d'
}

export interface ParticleEngine {
  readonly kind: 'webgl' | 'canvas2d'
  /** O passo em que a animação está (a legenda). */
  readonly step: StepId
  start(): void
  pause(): void
  resume(): void
  /** A pulada da rolagem: vai direto para o rosto em `ms` (600 por padrão; 0 = na hora) e para. */
  jumpToFace(ms?: number): void
  /** Cada formação alcançada ("pontos" no primeiro quadro desenhado). */
  onStep(callback: (step: StepId) => void): () => void
  /** Cada transformação que começa (os nomes do nexo somem quando o rosto começa a se formar). */
  onMorph(callback: (to: StepId, from: StepId) => void): () => void
  /** Fim do M3: hora da troca para o SVG. */
  onDone(callback: () => void): () => void
  /** A GPU caiu ou os shaders não compilaram: o herói mostra o rosto em SVG. */
  onLost(callback: () => void): () => void
  /** Para tudo e devolve a GPU (`WEBGL_lose_context`). */
  destroy(): void
}

export function createEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null {
  try {
    const webgl = options.prefer === 'canvas2d' ? null : createWebglEngine(canvas, options)
    if (webgl) return webgl
    // Um canvas que já abriu um contexto WebGL não abre o 2D: nesse caso, o 2D desenha num canvas novo, no mesmo lugar.
    let target = canvas
    if (!canvas.getContext('2d')) {
      target = canvas.cloneNode(false) as HTMLCanvasElement
      canvas.replaceWith(target)
    }
    return createCanvas2dEngine(target, options)
  } catch {
    return null
  }
}
