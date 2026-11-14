import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  BellRing,
  Bot,
  Brain,
  CalendarDays,
  Camera,
  Check,
  ChevronLeft,
  Copy,
  Download,
  Eye,
  FileText,
  Globe,
  Lock,
  MapPin,
  MessageCircle,
  Mic,
  Plus,
  QrCode,
  ReceiptText,
  RotateCcw,
  Send,
  Store,
  Trash2,
  Undo2,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

/**
 * Os ícones do site: traço genérico (lucide), nunca a marca de ninguém. WhatsApp, Pix, Google e Instagram aparecem
 * com o nome escrito e um destes ícones (spec v2, 7.1 item 5). Só os desta lista entram no pacote.
 */
const ICONS = {
  'arrow-down': ArrowDown,
  'arrow-right': ArrowRight,
  'arrow-up': ArrowUp,
  'bell-ring': BellRing,
  bot: Bot,
  brain: Brain,
  'calendar-days': CalendarDays,
  camera: Camera,
  check: Check,
  'chevron-left': ChevronLeft,
  copy: Copy,
  download: Download,
  eye: Eye,
  'file-text': FileText,
  globe: Globe,
  lock: Lock,
  'map-pin': MapPin,
  'message-circle': MessageCircle,
  mic: Mic,
  plus: Plus,
  'qr-code': QrCode,
  'receipt-text': ReceiptText,
  'rotate-ccw': RotateCcw,
  send: Send,
  store: Store,
  'trash-2': Trash2,
  'undo-2': Undo2,
} as const satisfies Record<string, LucideIcon>

export type IconName = keyof typeof ICONS

export const ICON_NAMES = Object.keys(ICONS) as IconName[]

export interface IconProps {
  name: IconName
  /** Lado em px (padrão 16). */
  size?: number
  /** Espessura do traço (padrão 1.75). */
  strokeWidth?: number
  className?: string
}

/** Um ícone de traço, desenhado no servidor, sempre decoração (`aria-hidden`): o nome fica no texto ao lado. */
export function Icon({ name, size = 16, strokeWidth = 1.75, className }: IconProps) {
  const Glyph = ICONS[name]
  return <Glyph size={size} strokeWidth={strokeWidth} aria-hidden="true" focusable="false" className={className} />
}
