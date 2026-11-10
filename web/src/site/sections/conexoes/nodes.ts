/**
 * Os nós do diagrama do 05 · Conexões (docs/MIRA_SITE.md, seção 4.7). Só o que funciona hoje é "pronto"; WhatsApp,
 * Pix e boleto e Google Maps são "em breve" (tracejados, sem ✓, sem sinal correndo). Gmail e Instagram ficam de fora.
 *
 * As marcas dos serviços de fora vêm do pacote simple-icons (dados CC0), como na tela Conexões do app: desenho e cor
 * da marca sem nenhuma mudança, sempre ao lado do nome e nunca como marca nossa. "Pix e boleto" usa a marca do Pix.
 *
 * `at`: o centro da pílula no diagrama largo (a partir de 1024 px), em % da largura e da altura do quadro. O centro do
 * nexo (o robô) fica em `HUB`.
 */
import { BellRing, FileText, Globe, MessageSquareText, Mic, Smartphone } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { siGooglemaps, siPix, siWhatsapp } from 'simple-icons'
import type { SimpleIcon } from 'simple-icons'

export interface DiagramPoint {
  readonly x: number
  readonly y: number
}

export interface ReadyNode {
  readonly id: string
  readonly name: string
  readonly detail: string
  readonly icon: LucideIcon
  readonly at: DiagramPoint
}

export interface SoonNode {
  readonly id: string
  readonly name: string
  readonly mark: SimpleIcon
  readonly at: DiagramPoint
}

export const HUB: DiagramPoint = { x: 55, y: 50 }

export const READY_NODES: readonly ReadyNode[] = [
  { id: 'conversa', name: 'Conversa', detail: 'texto, do seu jeito', icon: MessageSquareText, at: { x: 14, y: 14 } },
  { id: 'audio', name: 'Áudio', detail: 'entende português', icon: Mic, at: { x: 11, y: 50 } },
  { id: 'site', name: 'Seu site', detail: 'lido com o seu ok', icon: Globe, at: { x: 14, y: 86 } },
  { id: 'notas', name: 'Notas fiscais', detail: 'XML, foto e PDF (Pro)', icon: FileText, at: { x: 36, y: 8 } },
  { id: 'lembretes', name: 'Lembretes', detail: 'avisam na hora, no app', icon: BellRing, at: { x: 36, y: 92 } },
  { id: 'celular', name: 'No celular', detail: 'instala como app', icon: Smartphone, at: { x: 59, y: 6 } },
]

export const SOON_NODES: readonly SoonNode[] = [
  { id: 'whatsapp', name: 'WhatsApp Business', mark: siWhatsapp, at: { x: 87, y: 20 } },
  { id: 'pix', name: 'Pix e boleto', mark: siPix, at: { x: 89, y: 52 } },
  { id: 'maps', name: 'Google Maps', mark: siGooglemaps, at: { x: 87, y: 84 } },
]

export const NEXO_COPY = {
  liveTitle: 'Pronto hoje',
  soonTitle: 'Em breve',
  liveTag: 'Pronto',
  soonTag: 'Em breve',
  hub: 'Cérebro',
  note: 'Em breve quer dizer: ainda não funciona hoje.',
} as const
