/**
 * Os números do herói (docs/MIRA_SITE.md, seção 5): tamanhos do palco, quantidade de pontos, linha do tempo e ponteiro.
 * O motor (particles/), o realce (hero/heroClient.ts) e os testes leem daqui. Frente HERO.
 */
import { MOTION } from '../brand'

/** Palco por largura de referência (px): 375, 768 e 1280. A partir de 1024 px, duas colunas (palco à direita). */
export const STAGE_SIZES = {
  phone: { width: 343, height: 300 },
  tablet: { width: 704, height: 380 },
  /** 1024 a 1279 px: a mesma coluna da direita, um pouco mais baixa. */
  laptop: { width: 460, height: 440 },
  desktop: { width: 560, height: 520 },
} as const

/** Larguras da janela (px) em que o palco muda de tamanho. */
export const STAGE_BREAKPOINTS = { tablet: 768, laptop: 1024, desktop: 1280 } as const

/** A semente dos geradores (cartaz do servidor e motor no navegador: os mesmos pontos). */
export const SEED = 20261109

export const PARTICLES = {
  count: { desktop: 1400, tablet: 900, phone: 520 },
  /** Aparelho fraco (memória < 4 GB, menos de 4 núcleos) ou saveData: metade (um ponto sim, um não). */
  lowFactor: 0.5,
  canvas2dCap: { desktop: 600, phone: 360 },
  dprMax: 2,
  dprLow: 1.5,
  /** Se a mediana do quadro passar disso em `probeFrames` quadros, desenha um ponto sim, um não. */
  slowFrameMs: 22,
  probeFrames: 45,
  /** O cartaz do servidor leva 1 a cada `posterEvery` pontos da F1 do celular (520 pontos: 130 no cartaz). */
  posterEvery: 4,
  posterBase: 520,
  /** Grade dos pontos nas formas (px CSS). */
  gridPx: { desktop: 6, phone: 5 },
  /** Raio dos pontos das formas como fração do passo da grade. */
  dotRatio: 0.3,
  /** O flutuar de cada formação (px): F1 vivo; as outras quase paradas; o rosto parado (a troca para o SVG é exata). */
  driftPx: { f1: 3, f2: 0.5, f3: 0.8, f4: 0 },
} as const

export type StepId = 'pontos' | 'empresa' | 'nexo' | 'rosto'

/** A linha do tempo (ms desde o começo do motor), seção 5.4. */
export const TIMELINE = {
  canvasFadeIn: 300,
  p1: { from: 0, to: 1800 },
  m1: { from: 1800, to: 3400, maxDelay: 450 },
  /** A lâmpada acende em +400 ms (400 ms); depois, um brilho corre pelo toldo (600 ms). */
  p2: { from: 3400, to: 5600, lampAt: 400, lampMs: 400, shimmerAt: 900, shimmerMs: 600 },
  /** As ligações se desenham do centro para fora nos últimos `linksMs` do M2. */
  m2: { from: 5600, to: 7100, maxDelay: 350, linksMs: 500 },
  /**
   * Três sinais satélite → centro (900 ms cada, começando a cada 300 ms); o centro respira 1 → 1,15 → 1 quando eles
   * chegam; os nomes aparecem (a partir de 768 px), 80 ms um depois do outro.
   */
  p3: {
    from: 7100,
    to: 9500,
    signalsAt: 200,
    signalMs: 900,
    signalGap: 300,
    signals: 3,
    breatheAt: 1000,
    breatheMs: 800,
    breatheScale: 1.15,
    labelsStagger: 80,
  },
  m3: {
    from: 9500,
    to: 11100,
    /** Atraso de cada parte do rosto (ms desde o começo do M3). */
    partDelay: { head: [0, 300], ears: 350, stem: 350, eyes: 450, mouth: 600, tip: 700 },
    /** As ligações do nexo somem no começo do M3. */
    linesFadeMs: 400,
  },
  p4: { at: 11100, crossfadeAfter: 300, crossfadeMs: 350, winkAfter: 600, bubbleAfter: 900 },
  /** Pulada para o rosto quando a pessoa rola 40% do herói antes do fim. */
  jumpMs: 600,
  jumpScrollFraction: 0.4,
} as const

export const POINTER = {
  radiusPx: 72,
  pushPx: 9,
  springMs: 300,
  /** Força durante as transformações. */
  morphStrength: 0.4,
  /** Na loja (F2), no máximo isto: a fachada continua legível. */
  storefrontMaxPx: 4,
  touchRing: { radiusPx: 160, durationMs: 500, pushPx: 6 },
} as const

/** Chave da segunda visita na mesma aba: o rosto aparece direto (seção 5.5). */
export const INTRO_SEEN_KEY = 'site:intro'

/** O balão do robô: ms por letra e a pausa depois de pontuação (seção 6.4). */
export const BUBBLE = { charMs: MOTION.robotCharMs, punctuationMs: MOTION.typing.punctuationMs } as const
