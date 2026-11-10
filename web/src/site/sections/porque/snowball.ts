/**
 * O texto e o desenho do 01 · Por quê (docs/MIRA_SITE.md, seção 4.3): o manifesto e o gráfico "bola de neve" (o que
 * {nome} sabe da empresa crescendo com o uso). Modelos com marcadores: passam por `fill()` na hora de mostrar.
 */

export const MANIFESTO = [
  'Tocar uma pequena empresa é lembrar de mil coisas ao mesmo tempo: o horário de quem vem amanhã, a conta que vence na sexta, a nota que o contador pediu, o preço que a cliente perguntou. Quase tudo isso mora na cabeça do dono, ou espalhado pelo celular.',
  '{A nome} é uma IA feita para guardar isso com você. Você conta uma vez, por texto ou áudio, e {ela} anota no Cérebro da empresa, com a origem de cada informação.',
  '{Ela} anota. {Ela} lembra. {Ela} lê as notas. E fica de olho. Quanto mais você usa, mais {ela} sabe do seu negócio, e menos você precisa explicar.',
] as const

/** O que o gráfico mostra crescendo junto com o uso (etiquetas ao longo da curva). */
export const SNOWBALL_TAGS = ['horários', 'preços', 'endereço', 'formas de pagamento', 'contas do mês', 'jeito de falar'] as const

/** A curva da bola de neve, de (0, 0) a (1, 1): começa devagar e sobe cada vez mais. */
const curve = (t: number) => ({ x: 0.03 + 0.94 * t, y: 0.05 + 0.88 * t ** 2.35 })

/**
 * Pontos igualmente espaçados ao longo da curva (pelo comprimento, num quadro 4:3), em % da área do gráfico. Puro e
 * determinístico: o HTML do servidor e o do navegador batem.
 */
export function snowballDots(count = 34): { x: number; y: number }[] {
  const steps = 400
  const samples = Array.from({ length: steps + 1 }, (_, i) => curve(i / steps))
  const lengths = [0]
  for (let i = 1; i < samples.length; i++) {
    const dx = (samples[i].x - samples[i - 1].x) * 4
    const dy = (samples[i].y - samples[i - 1].y) * 3
    lengths.push(lengths[i - 1] + Math.hypot(dx, dy))
  }
  const total = lengths[lengths.length - 1]
  const dots: { x: number; y: number }[] = []
  let j = 0
  for (let k = 0; k < count; k++) {
    const target = (total * k) / (count - 1)
    while (j < lengths.length - 1 && lengths[j] < target) j++
    dots.push({ x: Math.round(samples[j].x * 1000) / 10, y: Math.round(samples[j].y * 1000) / 10 })
  }
  return dots
}

/**
 * Em que ponto da curva cada etiqueta fica presa, e de que lado (a etiqueta nunca cobre a curva). No alto, onde a curva
 * sobe quase reta perto da borda direita, todas ficam à esquerda: no celular não sobra espaço do outro lado.
 */
export const TAG_AT: readonly { readonly dot: number; readonly side: 'left' | 'right' }[] = [
  { dot: 9, side: 'right' },
  { dot: 14, side: 'left' },
  { dot: 19, side: 'right' },
  { dot: 23, side: 'left' },
  { dot: 27, side: 'left' },
  { dot: 31, side: 'left' },
]
