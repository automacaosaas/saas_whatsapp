/**
 * Os números do herói da v2 (spec, seções 1.2, 1.4 e 1.7): quebras do palco, a poeira de dados, a quantidade de
 * partículas e a linha do tempo da história "o céu vira o planeta". O palco e os cartões (hero/system.ts), a poeira
 * (hero/dust.ts), o realce (hero/heroClient.ts), o motor (particles/) e os testes leem daqui. Sem dependências.
 */
export { INTRO_SEEN_KEY } from './seen'

/** Larguras da janela (px) em que o palco muda de tamanho. */
export const STAGE_BREAKPOINTS = { tablet: 768, laptop: 1024, desktop: 1280 } as const

/** A semente dos geradores (o cartaz do servidor, a poeira de dados e o motor no navegador: os mesmos pontos). */
export const SEED = 20261109

/**
 * A poeira de dados (spec 1.2 e 4.7): 0s e 1s parados no céu do herói, um `<text>` por largura. Mono do sistema 12 px,
 * luar a 12% (40% debaixo da lanterna do ponteiro). Uma grade de 64 px, cada dígito deslocado até ±14 px.
 */
export const DUST = {
  gridPx: 64,
  jitterPx: 14,
  fontPx: 12,
  opacity: 0.12,
  lanternOpacity: 0.4,
  /** O raio da lanterna que segue o ponteiro (≥ 1024 px, ponteiro fino). */
  lanternPx: 140,
  /** As bordas do herói apagam a poeira nesta distância. */
  edgeFadePx: 80,
  /** Nada a menos de tantos raios do centro do planeta. */
  planetClearR: 2.4,
} as const

export const PARTICLES = {
  /** No máximo, por largura (spec 1.7). */
  count: { desktop: 900, tablet: 700, phone: 320 },
  /** Aparelho fraco (memória < 4 GB, menos de 4 núcleos): metade (um ponto sim, um não). */
  lowFactor: 0.5,
  /** Abaixo de 768 px o motor desenha em Canvas 2D. */
  canvas2dBelow: 768,
  dprMax: 2,
  /** O cartaz do servidor leva 1 a cada `posterEvery` partículas. */
  posterEvery: 4,
  /** O dígito: mono do sistema 12 px (hero/digits.ts) num quadrado de 16 px (o sprite). */
  glyphPx: 12,
  glyphCellPx: 16,
  /** A nuvem em volta do centro do planeta no céu: 40% das partículas, sigma em raios do planeta. */
  cloudShare: 0.4,
  cloudSigmaR: 1.6,
  /** A estrela quente do céu: para cima e para a esquerda de onde o planeta vai ficar (em raios), e o raio dela em px. */
  star: { dxR: -1.9, dyR: -1.1, px: 2.6 },
  /**
   * O flutuar (px) e o brilho no céu de dados; 1 em cada `flipEvery` dígitos troca 0 ↔ 1 uma vez. O flutuar só começa
   * depois que o cartaz saiu (entre os dois instantes de `driftRampS`, em s): canvas e cartaz nunca se desencontram.
   */
  driftPx: 2,
  driftRampS: [0.35, 0.75],
  twinkle: [0.8, 1],
  flipEvery: 10,
  /** A troca acontece entre estes instantes (ms). */
  flipWindow: [120, 560],
  /** O dígito vira ponto nos primeiros 40% do caminho de cada partícula. */
  glyphFadeUntil: 0.4,
  /**
   * Passo da grade do crescente (px): 5 (4 no celular); abre mais se as partículas não bastarem. Os pontos da malha
   * (a cada 7 px) e das órbitas (a cada 7,5) estão em hero/system.ts (`LATTICE`, `ORBIT_DOTS`): o SVG usa os mesmos.
   */
  gridPx: { crescent: 5, crescentPhone: 4 },
  /** O crescente fica com no máximo esta parte das partículas luar (o resto desenha as órbitas). */
  crescentShare: 0.72,
} as const

/** A linha do tempo (ms de relógio de parede desde o primeiro quadro do motor), spec 1.4. Roda uma vez e para. */
export const TIMELINE = {
  canvasFadeIn: 300,
  posterHideAt: 350,
  /** Céu de dados. */
  ceu: [0, 600],
  /** Os dados viram o planeta: atraso de 0 a `maxDelay` pela distância ao centro, arco perpendicular de 12%. */
  morph: { from: 600, to: 2200, maxDelay: 300, arc: 0.12 },
  /** Os cartões pousam, um por um (`at` na ordem nota, pix, mensagem, agenda, aprovacao), 26° atrás na órbita. */
  cards: { at: [2000, 2140, 2280, 2420, 2560], ms: 700, behindDeg: 26, scaleFrom: 0.9 },
  /** Canvas → SVG nítido; o brilho quente acende em `glowMs`. */
  crossfade: [2200, 2600],
  glowMs: 600,
  /** Fim: motor destruído, GPU devolvida, `data-phase="done"`. */
  stop: 3400,
  /**
   * O prazo: o tempo visível máximo da história, com qualquer taxa de quadros. O motor nem chega nele: um temporizador
   * solta o fim em `stop` (particles/core.ts). Os testes conferem que `stop` ≤ `deadline` ≤ 3,7 s (a aceitação).
   */
  deadline: 3600,
  /** O brilho que corre a borda do botão (só no build do app), no fim da história. */
  glintMs: 900,
} as const

/**
 * As deixas da história, na ordem: o que o motor avisa ao realce (hero/heroClient.ts), que troca os atributos do
 * palco. `sky` é o primeiro quadro desenhado (o relógio começa ali).
 */
export const CUES = [
  { id: 'sky', at: 0 },
  { id: 'poster', at: TIMELINE.posterHideAt },
  { id: 'cards', at: TIMELINE.cards.at[0] },
  { id: 'crossfade', at: TIMELINE.crossfade[0] },
  { id: 'done', at: TIMELINE.stop },
] as const

export type CueId = (typeof CUES)[number]['id']

/** Quando a história começa, pausa e pula (spec 1.4). */
export const STORY = {
  /** Começa (e só anda) com pelo menos 35% do palco à vista. */
  startVisible: 0.35,
  /** Se o fim do palco sobe acima de 30% da janela antes do fim, pula para o fim. */
  skipAboveViewport: 0.3,
  /** Sem o motor (script que não rodou): o CSS mostra o sistema pronto depois disso. */
  failSafeMs: 6000,
} as const

/** Depois do fim, só a pessoa mexe: a rolagem leva `--p` de 0 a 1 em 80% da altura do herói. */
export const SCRUB = { range: 0.8, orbitDeg: 16, risePx: 28 } as const

/** O ponteiro (≥ 1024 px, ponteiro fino): os cartões de trás e os da frente se deslocam em sentidos opostos. */
export const POINTER = { back: [-6, -4], front: [10, 6], ms: 900, minWidth: 1024 } as const
