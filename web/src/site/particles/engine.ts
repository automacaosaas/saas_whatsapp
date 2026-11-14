/**
 * O motor de partículas do herói (spec v2, 1.4 e 1.7): o céu de dados que vira o planeta, uma vez. Carregado sob
 * demanda, depois da primeira pintura (o realce `hero/heroClient.ts` importa este módulo na folga do navegador).
 *
 * `createEngine` tenta WebGL (o contexto `webgl2` e, sem ele, `webgl`; os mesmos shaders GLSL ES 1.00 rodam nos dois),
 * depois Canvas 2D; sem os dois, `null` (o palco fica com o SVG parado). A perda do contexto (`webglcontextlost`)
 * também cai para o SVG, pelo `onLost`.
 */
import type { CueId } from '../hero/config'
import type { SystemSize } from '../hero/system'
import { createCanvas2dEngine } from './engine-2d'
import { createWebglEngine } from './engine-webgl'

export interface EngineOptions {
  /** Quantidade de partículas (hero/config.ts, conforme o aparelho). */
  count: number
  /** devicePixelRatio já limitado (no máximo 2). */
  dpr: number
  seed: number
  /** O palco de referência em uso (pela largura da janela): as formações saem dele. */
  size: SystemSize
  /** Uma partícula a cada `stride` índices (o aparelho fraco usa 2: metade, e todas as do cartaz continuam lá). */
  stride?: number
  /**
   * `canvas2d` pula o WebGL. No celular, abrir um contexto WebGL trava a página por dezenas a centenas de ms (o driver
   * da GPU sobe na hora), mais do que desenhar ~320 dígitos custa no Canvas 2D. Padrão `webgl` (com o 2D como queda).
   */
  prefer?: 'webgl' | 'canvas2d'
}

export interface ParticleEngine {
  readonly kind: 'webgl' | 'canvas2d'
  /** Tempo visível da história (ms de relógio de parede, sem as pausas), a partir do primeiro quadro desenhado. */
  readonly elapsed: number
  start(): void
  pause(): void
  resume(): void
  /** Pula para o fim agora: solta as deixas que faltam, na ordem, e para. */
  finish(): void
  /** As deixas da história (`CUES`): `sky` no primeiro quadro, depois `poster`, `cards`, `crossfade` e `done`. */
  onCue(callback: (cue: CueId) => void): () => void
  /** A GPU caiu ou os shaders não compilaram: o herói mostra o sistema em SVG. */
  onLost(callback: () => void): () => void
  /** Para tudo e devolve a GPU (o motor já a devolve sozinho logo depois do último quadro desenhado). */
  destroy(): void
}

export function createEngine(canvas: HTMLCanvasElement, options: EngineOptions): ParticleEngine | null {
  try {
    const webgl = options.prefer === 'canvas2d' ? null : createWebglEngine(canvas, options)
    if (webgl) return webgl
    // Um canvas que já abriu um contexto WebGL não abre o 2D: nesse caso, o 2D desenha num canvas novo, no mesmo lugar.
    let target = canvas
    if (options.prefer !== 'canvas2d') {
      target = canvas.cloneNode(false) as HTMLCanvasElement
      canvas.replaceWith(target)
    }
    return createCanvas2dEngine(target, options)
  } catch {
    return null
  }
}
