import { Camera, CreditCard, Globe, Mail, MapPin, MessageCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { APP_NAME } from '../config'
import type { ConnectorId, PermissionLevel } from '../lib/types'

export function Logo({ size = 28, withName = true }: { size?: number; withName?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2">
      <img src="/favicon.svg" width={size} height={size} alt="" />
      {withName && <span className="text-[17px] font-semibold tracking-tight">{APP_NAME}</span>}
    </span>
  )
}

const connectorStyle: Record<ConnectorId, { icon: typeof Globe; bg: string }> = {
  whatsapp: { icon: MessageCircle, bg: 'bg-emerald-500' },
  google_maps: { icon: MapPin, bg: 'bg-sky-500' },
  gmail: { icon: Mail, bg: 'bg-rose-500' },
  site: { icon: Globe, bg: 'bg-violet-500' },
  payments: { icon: CreditCard, bg: 'bg-amber-500' },
  instagram: { icon: Camera, bg: 'bg-fuchsia-500' },
}

export function ConnectorIcon({ id, size = 'md' }: { id: ConnectorId; size?: 'sm' | 'md' }) {
  const { icon: Icon, bg } = connectorStyle[id]
  const box = size === 'sm' ? 'h-7 w-7 rounded-lg' : 'h-10 w-10 rounded-xl'
  return (
    <span className={`${box} ${bg} inline-flex shrink-0 items-center justify-center text-white`}>
      <Icon size={size === 'sm' ? 15 : 20} strokeWidth={2.2} />
    </span>
  )
}

export const permissionLabels: Record<PermissionLevel, { label: string; hint: string }> = {
  read: { label: 'Só ler', hint: 'O agente aprende, mas não faz nada nessa ferramenta.' },
  suggest: { label: 'Sugerir', hint: 'O agente escreve rascunhos. Você envia.' },
  approve: { label: 'Agir com aprovação', hint: 'O agente prepara tudo e espera seu ok nas ações importantes.' },
  auto: { label: 'Agir sozinho', hint: 'O agente cuida de tudo e você acompanha pelo histórico.' },
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-[15px] text-neutral-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

export function Toggle({ on, onChange, label }: { on: boolean; onChange: () => void; label: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={onChange}
      className={`relative h-6 w-11 shrink-0 rounded-full transition ${on ? 'bg-neutral-900' : 'bg-neutral-300'}`}
    >
      <span
        className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${on ? 'left-[22px]' : 'left-0.5'}`}
      />
    </button>
  )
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
      className={`${color} inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-sm font-semibold text-white`}
    >
      {initials}
    </span>
  )
}
