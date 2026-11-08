import { Check } from 'lucide-react'
import { useState } from 'react'
import { PageHeader } from '../components/ui'
import { PRO_INCLUDED_CONVERSATIONS, PRO_PRICE } from '../config'
import { useStore } from '../lib/store'

const free = [
  'Agente que conhece sua empresa',
  'Cérebro montado a partir do site e do Google Maps',
  'Chat com o agente para testar ideias',
  'Conversas de demonstração',
]

const pro = [
  'Tudo do grátis',
  'WhatsApp Business conectado',
  'Agente atendendo clientes, com você assumindo quando quiser',
  'Cobranças, lembretes e confirmações automáticas',
  'Pagamentos: boletos, Pix e assinaturas',
  `${PRO_INCLUDED_CONVERSATIONS.toLocaleString('pt-BR')} conversas por mês incluídas`,
]

export function Plans() {
  const { me, setPlan } = useStore()
  const [error, setError] = useState('')
  const isPro = me?.plan === 'pro'
  const canSwitch = me?.canSwitchPlan ?? false

  const choose = async (plan: 'free' | 'pro') => {
    setError('')
    try {
      await setPlan(plan)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado.')
    }
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl px-5 py-8">
        <PageHeader title="Planos" subtitle="Comece grátis. Quando quiser que o agente cuide de verdade, ative o Pro." />

        {error && (
          <p role="alert" className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {error}
          </p>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-3xl p-6 ring-1 ring-black/10">
            <p className="font-medium">Grátis</p>
            <p className="mt-3 text-4xl font-semibold tracking-tight">R$ 0</p>
            <p className="mt-1 text-sm text-neutral-500">Para conhecer o agente</p>
            <ul className="mt-6 space-y-2.5">
              {free.map((f) => (
                <Item key={f} text={f} />
              ))}
            </ul>
            <button
              type="button"
              disabled={!isPro || !canSwitch}
              onClick={() => choose('free')}
              className="mt-8 w-full rounded-full py-3 text-sm font-medium ring-1 ring-black/15 disabled:text-neutral-400"
            >
              {isPro ? 'Voltar para o grátis' : 'Seu plano atual'}
            </button>
          </div>

          <div className="relative overflow-hidden rounded-3xl bg-neutral-900 p-6 text-white">
            <div className="brand-gradient absolute -right-16 -top-16 h-48 w-48 rounded-full opacity-60 blur-3xl" />
            <p className="relative font-medium">Pro</p>
            <p className="relative mt-3 text-4xl font-semibold tracking-tight">
              {PRO_PRICE}
              <span className="text-base font-normal text-white/60">/mês</span>
            </p>
            <p className="relative mt-1 text-sm text-white/60">O agente cuidando da sua empresa</p>
            <ul className="relative mt-6 space-y-2.5">
              {pro.map((f) => (
                <Item key={f} text={f} dark />
              ))}
            </ul>
            <button
              type="button"
              disabled={isPro || !canSwitch}
              onClick={() => choose('pro')}
              className="relative mt-8 w-full rounded-full bg-white py-3 text-sm font-medium text-neutral-900 disabled:bg-white/20 disabled:text-white"
            >
              {isPro ? 'Seu plano atual' : 'Assinar o Pro'}
            </button>
            {!isPro && (
              <p className="relative mt-3 text-center text-xs text-white/50">
                {canSwitch ? 'Ambiente de teste: o plano muda sem cobrança.' : 'Checkout em breve.'}
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function Item({ text, dark }: { text: string; dark?: boolean }) {
  return (
    <li className="flex gap-2.5 text-sm">
      <Check size={17} className={`mt-0.5 shrink-0 ${dark ? 'text-emerald-400' : 'text-emerald-600'}`} />
      <span className={dark ? 'text-white/85' : 'text-neutral-700'}>{text}</span>
    </li>
  )
}
