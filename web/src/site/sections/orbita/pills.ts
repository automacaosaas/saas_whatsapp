/**
 * As onze pílulas de "Na órbita da sua empresa": tudo o que a Luvela acompanha, só com o nome. Os nomes de terceiros
 * (WhatsApp, Pix, Google, Instagram) aparecem escritos, com um ícone genérico: sem logo de ninguém.
 *
 * Cada pílula mora numa órbita (`ring`: `in`, a de dentro, com os 5 nomes mais curtos; `out`, a de fora, com 6: a de
 * dentro gira um pouco mais rápido, e só com os nomes curtos lá nenhuma pílula passa por cima de outra quando uma
 * alcança a outra, de 768 a 1920 px) e num lugar dela (`slot`,
 * em graus: 90 é a frente, embaixo do planeta; 270 é o fundo, em cima). No celular as duas viram uma órbita só, larga,
 * e as onze se espalham por ela na ordem da lista, a cada 360/11 graus (o CSS calcula pelo índice). O CSS (site.css,
 * bloco "Na órbita") faz o resto: a posição na elipse, a escala e a tinta de cada pílula saem do ângulo.
 *
 * A ordem é a do texto (e a da entrada): o WhatsApp está na frente; a Agenda vem logo atrás, na órbita de dentro, e o
 * Pix atrás dela. Na frente as órbitas andam da esquerda para a direita, então, dentro de cada órbita, as pílulas
 * passam diante do planeta na ordem da lista.
 */
import type { IconName } from '../../ui/Icon'

export type OrbitRing = 'in' | 'out'

export interface OrbitPill {
  readonly name: string
  readonly icon: IconName
  readonly ring: OrbitRing
  /** O lugar na órbita, em graus (90 = frente, 270 = fundo). */
  readonly slot: number
}

export const ORBIT_PILLS: readonly OrbitPill[] = [
  { name: 'WhatsApp', icon: 'message-circle', ring: 'out', slot: 90 },
  { name: 'Agenda', icon: 'calendar-days', ring: 'in', slot: 126 },
  { name: 'Pix', icon: 'qr-code', ring: 'in', slot: 198 },
  { name: 'Notas fiscais', icon: 'file-text', ring: 'out', slot: 150 },
  { name: 'Contas a pagar', icon: 'receipt-text', ring: 'out', slot: 210 },
  { name: 'Lembretes', icon: 'bell-ring', ring: 'out', slot: 270 },
  { name: 'Avisos', icon: 'eye', ring: 'in', slot: 270 },
  { name: 'Áudios', icon: 'mic', ring: 'in', slot: 342 },
  { name: 'Seu site', icon: 'globe', ring: 'out', slot: 330 },
  { name: 'Google', icon: 'map-pin', ring: 'in', slot: 54 },
  { name: 'Instagram', icon: 'camera', ring: 'out', slot: 30 },
]

