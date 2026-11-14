// A lua do mês: o desenho do medidor de uso que mora ao lado do microfone (porte de ux/build/runtime.js, sem mudar a
// geometria). Sem dependências: o caminho sai daqui e as cores vêm do CSS (index.css, classes `moon-*`).
//
// p = fração do mês usada (0 a 1). A parte cheia cresce como as fases da lua, na inclinação de 22° do símbolo: é a lua
// menos uma "sombra" do mesmo raio, deslocada na direção do corte do símbolo, com o deslocamento achado por bisseção
// para a ÁREA cheia ser exatamente p (o que enche é proporcional ao uso). A lua nunca leva o ponto de luz do símbolo:
// ela é medidor, não logo.
import type { UsageMeter } from './types'

const R = 50
const C = 50
const TILT = (22 * Math.PI) / 180
/** A sombra sai na direção do corte do símbolo: para cima, 22° para a esquerda. */
const U = { x: -Math.sin(TILT), y: -Math.cos(TILT) }

/** O disco inteiro (a lua cheia), no `viewBox="0 0 100 100"`. */
export const MOON_DISC = 'M0 50a50 50 0 1 0 100 0a50 50 0 1 0 -100 0Z'

/** Com `tiny` (usou algo, mas menos de 1%), a lua mostra um fio: 0,4%. */
export const TINY_FRACTION = 0.004

/** Até 35% o contorno da lua nova ainda aparece; daí em diante a parte cheia já desenha a lua. */
const RIM_FADE_UNTIL = 0.35

/** Duas casas (ou `digits`), sem "-0": o caminho fica curto e igual em todo navegador. */
export function formatUnits(n: number, digits = 2): string {
  const scale = 10 ** digits
  const v = Math.round(n * scale) / scale
  return Object.is(v, -0) ? '0' : String(v)
}

/**
 * Abaixo de 5% a corda entre as pontas fica a centésimos do diâmetro: arredondada em duas casas, ela passaria do
 * diâmetro, e o navegador (que aumenta o raio de um arco curto demais) desenharia dois meios círculos iguais, sem área.
 * Ali, quatro casas (seis abaixo de 1%, o fio do uso ínfimo).
 */
const FINE_BELOW = 0.05
const FINER_BELOW = 0.01

/** Área da lente entre dois círculos de raio R com os centros a `d` de distância. */
function lens(d: number): number {
  return d >= 2 * R ? 0 : 2 * R * R * Math.acos(d / (2 * R)) - (d / 2) * Math.sqrt(4 * R * R - d * d)
}

/** A fração cheia quando a sombra está a `s` do centro (0: lua nova; 100 ou mais: lua cheia). */
export function litFraction(s: number): number {
  return 1 - lens(s) / (Math.PI * R * R)
}

/**
 * O caminho da parte cheia: vazio na lua nova, o disco inteiro na lua cheia, e no meio dois arcos (o grande da lua pelo
 * lado cheio e o da sombra por dentro). Área = p, exata pela bisseção.
 */
export function litPath(p: number): string {
  if (!(p > 0.0005)) return ''
  if (p >= 0.9995) return MOON_DISC
  let lo = 0
  let hi = 2 * R
  for (let i = 0; i < 48; i++) {
    const mid = (lo + hi) / 2
    if (litFraction(mid) < p) lo = mid
    else hi = mid
  }
  const s = (lo + hi) / 2
  const mx = C + (s / 2) * U.x
  const my = C + (s / 2) * U.y
  const h = Math.sqrt(R * R - (s / 2) * (s / 2))
  const v = { x: -U.y, y: U.x }
  const digits = p < FINER_BELOW ? 6 : p < FINE_BELOW ? 4 : 2
  const a = `${formatUnits(mx + h * v.x, digits)} ${formatUnits(my + h * v.y, digits)}`
  const b = `${formatUnits(mx - h * v.x, digits)} ${formatUnits(my - h * v.y, digits)}`
  return `M${a}A50 50 0 1 1 ${b}A50 50 0 0 0 ${a}Z`
}

/** Espessura do contorno da lua nova, em px na tela (fina como os ícones de traço da caixa). */
export function rimWidth(sizePx: number): number {
  return sizePx >= 32 ? 1.5 : sizePx >= 18 ? 1.1 : 1
}

/** O contorno aparece na lua nova e some até 35%. */
export function rimOpacity(p: number): number {
  return Math.max(0, Math.min(1, 1 - p / RIM_FADE_UNTIL))
}

/**
 * O fio: quanto o crescente mais fino passa do contorno da lua nova, em px na tela. Medido no Chrome a 18 px: abaixo
 * de ~2% o crescente de área exata não acende pixel nenhum (ele tem 0,06 px no uso ínfimo e 0,28 px em 2%), e até ~10%
 * fica escondido debaixo do contorno, que tem quase a mesma cor. Com 0,75 px além do contorno, quem já usou alguma
 * coisa vê a lua começar a encher.
 */
const THREAD_OVER_RIM_PX = 0.75

/** A menor fração que a lua desenha num tamanho (o fio): ~13% da área a 18 px, ~7% a 40 px, ~6% a 48 px. */
export function threadFraction(sizePx: number): number {
  const thickness = rimWidth(sizePx) + THREAD_OVER_RIM_PX
  return litFraction((thickness * 2 * R) / sizePx)
}

/**
 * Quanto da lua é desenhado para um uso `p` num tamanho: a lua nova (0) fica vazia; qualquer uso desenha pelo menos o
 * fio (um crescente fino que dá para ver); daí em diante a área cheia é exatamente o uso. O número de verdade continua
 * no nome do botão, na dica e no detalhe ("menos de 1%", "3%").
 */
export function visibleFraction(p: number, sizePx: number): number {
  if (!(p > 0)) return 0
  if (p >= 1) return 1
  return Math.max(p, threadFraction(sizePx))
}

/** O mês encheu: lua cheia ("100%", "mês cheio"). */
export function isFull(meter: Pick<UsageMeter, 'percent' | 'state'>): boolean {
  return meter.state === 'economy' || meter.state === 'paused' || meter.percent >= 100
}

/** Quanto da lua fica cheio para um uso do mês: a porcentagem do servidor (piso), um fio quando é ínfimo. */
export function moonFraction(meter: Pick<UsageMeter, 'percent' | 'tiny' | 'state'>): number {
  if (isFull(meter)) return 1
  if (meter.tiny && meter.percent < 1) return TINY_FRACTION
  return Math.max(0, Math.min(1, meter.percent / 100))
}

/** De 80% em diante (perto do limite, econômico ou pausado), a parte cheia troca o cinza pela tinta noite. */
export function isStrong(meter: Pick<UsageMeter, 'state'>): boolean {
  return meter.state !== 'ok'
}
