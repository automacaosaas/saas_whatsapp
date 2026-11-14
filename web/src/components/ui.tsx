import { CreditCard, Globe } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { siGmail, siGooglemaps, siInstagram, siWhatsapp } from 'simple-icons'
import type { SimpleIcon } from 'simple-icons'
import { ApiError, isRateLimited } from '../lib/api'
import type { ConnectorId } from '../lib/types'

// A marca oficial de cada serviço vem do pacote simple-icons (dados CC0): desenho e cor da marca sem nenhuma mudança,
// sempre ao lado do nome do serviço e nunca como logo da Luvela. Site e links e Pagamentos não são uma marca só, então
// ficam com ícones neutros.
type ConnectorMark = { brand: SimpleIcon } | { icon: LucideIcon }

const connectorMarks: Record<ConnectorId, ConnectorMark> = {
  whatsapp: { brand: siWhatsapp },
  google_maps: { brand: siGooglemaps },
  gmail: { brand: siGmail },
  instagram: { brand: siInstagram },
  site: { icon: Globe },
  payments: { icon: CreditCard },
}

/** Logo do serviço num quadrado branco. Cada marca tem nome para leitores de tela ("Logo do WhatsApp"). */
export function ConnectorIcon({ id, size = 'md' }: { id: ConnectorId; size?: 'sm' | 'md' }) {
  const mark = connectorMarks[id]
  const box = size === 'sm' ? 'h-7 w-7 rounded-lg' : 'h-10 w-10 rounded-xl'
  const px = size === 'sm' ? 15 : 20
  if ('brand' in mark) {
    const { title, hex, path } = mark.brand
    return (
      <span className={`${box} inline-flex shrink-0 items-center justify-center bg-white ring-1 ring-black/10`}>
        <svg role="img" aria-label={`Logo do ${title}`} viewBox="0 0 24 24" width={px} height={px} fill={`#${hex}`}>
          <path d={path} />
        </svg>
      </span>
    )
  }
  const Icon = mark.icon
  return (
    <span className={`${box} inline-flex shrink-0 items-center justify-center bg-white text-slate-700 ring-1 ring-black/10`}>
      <Icon size={px} strokeWidth={2} aria-hidden="true" />
    </span>
  )
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 max-w-2xl text-[15px] text-mira-muted">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

const alertTone = {
  error: 'bg-red-50 text-red-700',
  // Limite de uso (429): não é um erro de quem pediu, só uma pausa. O ocre de atenção da marca, sem o vermelho de "deu
  // errado" (e sem o âmbar, que perto do robô parecia uma segunda luz).
  wait: 'bg-luvela-atencao-fundo text-luvela-atencao-texto ring-1 ring-luvela-atencao-grafico/30',
}

/** Mensagem de erro, anunciada por leitores de tela. */
export function Alert({
  children,
  className = '',
  tone = 'error',
}: {
  children: ReactNode
  className?: string
  tone?: keyof typeof alertTone
}) {
  return (
    <p role="alert" className={`rounded-xl px-4 py-3 text-sm ${alertTone[tone]} ${className}`}>
      {children}
    </p>
  )
}

/**
 * Erro de um pedido ao servidor, com a mensagem amigável dele. Quando falta plano (402), já mostra o caminho para os
 * planos; quando é limite de uso (429), aparece em tom calmo.
 */
export function ErrorAlert({ error, className, children }: { error: Error; className?: string; children?: ReactNode }) {
  return (
    <Alert className={className} tone={isRateLimited(error) ? 'wait' : 'error'}>
      {error.message}
      {error instanceof ApiError && error.status === 402 && (
        <>
          {' '}
          <Link to="/planos" className="font-semibold underline">
            Ver planos
          </Link>
        </>
      )}
      {children}
    </Alert>
  )
}

/** Liga/desliga. O ::before invisível leva a área de toque a 44 px sem mudar o desenho. */
export function Toggle({ on, onChange, label }: { on: boolean; onChange: () => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={onChange}
      className={`relative h-6 w-11 shrink-0 rounded-full transition-colors duration-200 before:absolute before:-inset-2.5 before:content-[''] ${on ? 'bg-emerald-600' : 'bg-slate-500'}`}
    >
      <span
        className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all duration-200 ease-mira ${on ? 'left-[22px]' : 'left-0.5'}`}
      />
    </button>
  )
}

/** Marca das conversas de demonstração: ninguém confunde o exemplo com um cliente de verdade. */
export function DemoChip() {
  return <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-600">Exemplo</span>
}

// As conversas de exemplo guardadas no aparelho antes da troca ainda trazem o tom 400, em que o branco não passa no
// contraste (de 1,7:1 a 2,7:1): esses viram o tom 700 do mesmo matiz, acima de 4,5:1. O âmbar (o 400 e o 700 que veio
// depois) vira um verde frio (5,48:1): um disco quente perto do robô parecia uma segunda luz, e a luz é uma só por tela.
const AVATAR_TONES: Record<string, string> = {
  'bg-violet-400': 'bg-violet-700',
  'bg-sky-400': 'bg-sky-700',
  'bg-amber-400': 'bg-emerald-700',
  'bg-amber-700': 'bg-emerald-700',
}

export function Avatar({ name, color }: { name: string; color: string }) {
  const initials = name
    .split(' ')
    .slice(0, 2)
    .map((p) => p[0])
    .join('')
    .toUpperCase()
  return (
    <span
      className={`${AVATAR_TONES[color] ?? color} inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white`}
    >
      {initials}
    </span>
  )
}
