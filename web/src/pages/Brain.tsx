import { Building2, CircleDollarSign, Link2, Loader2, Repeat, Users, Waypoints } from 'lucide-react'
import { useState } from 'react'
import { PageHeader } from '../components/ui'
import { useStore } from '../lib/store'
import type { LayerId } from '../lib/types'

const layerStyle: Record<LayerId, { icon: typeof Users; color: string; bar: string }> = {
  identity: { icon: Building2, color: 'bg-violet-50 text-violet-600', bar: 'bg-violet-500' },
  channels: { icon: Waypoints, color: 'bg-emerald-50 text-emerald-600', bar: 'bg-emerald-500' },
  customers: { icon: Users, color: 'bg-sky-50 text-sky-600', bar: 'bg-sky-500' },
  finance: { icon: CircleDollarSign, color: 'bg-amber-50 text-amber-600', bar: 'bg-amber-500' },
  routines: { icon: Repeat, color: 'bg-rose-50 text-rose-600', bar: 'bg-rose-500' },
}

const TARGET = 5

export function Brain() {
  const { me, brain, readSite } = useStore()
  const [url, setUrl] = useState(me?.company.site ?? '')
  const [reading, setReading] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)
  const total = brain.reduce((n, l) => n + Math.min(l.facts.length, TARGET), 0)
  const pct = brain.length ? Math.round((total / (TARGET * brain.length)) * 100) : 0

  const read = async () => {
    const value = url.trim()
    if (!value || reading) return
    setReading(true)
    setMessage(null)
    try {
      setMessage({ ok: true, text: await readSite(value) })
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : 'Algo deu errado.' })
    } finally {
      setReading(false)
    }
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl px-5 py-8">
        <PageHeader
          title={`Cérebro da ${me?.company.name ?? 'empresa'}`}
          subtitle="Tudo o que o agente sabe, organizado em camadas. Quanto mais completo, melhor ele trabalha."
          action={
            <div className="text-right">
              <p className="text-2xl font-semibold">{pct}%</p>
              <p className="text-xs text-neutral-500">completo</p>
            </div>
          }
        />

        <div className="mb-6 flex flex-col gap-2 rounded-2xl bg-neutral-50 p-3 sm:flex-row">
          <label className="flex flex-1 items-center gap-2 rounded-xl bg-white px-3 ring-1 ring-black/10">
            <Link2 size={16} className="text-neutral-400" />
            <input
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && read()}
              placeholder="Cole o link do site ou do Google Maps"
              aria-label="Link do site"
              className="min-w-0 flex-1 bg-transparent py-2.5 text-[15px] focus:outline-none"
            />
          </label>
          <button
            type="button"
            onClick={read}
            disabled={reading || !url.trim()}
            className="flex items-center justify-center gap-2 rounded-xl bg-neutral-900 px-5 py-2.5 text-sm font-medium text-white disabled:bg-neutral-300"
          >
            {reading && <Loader2 size={15} className="animate-spin" />}
            {reading ? 'Lendo…' : 'Ler e aprender'}
          </button>
        </div>

        {message && (
          <p
            role="status"
            className={`-mt-3 mb-6 rounded-xl px-4 py-3 text-sm ${message.ok ? 'bg-emerald-50 text-emerald-800' : 'bg-rose-50 text-rose-700'}`}
          >
            {message.text}
          </p>
        )}

        <div className="relative space-y-3">
          {brain.map((layer, i) => {
            const style = layerStyle[layer.id]
            const Icon = style.icon
            const fill = Math.min(layer.facts.length / TARGET, 1)
            return (
              <section key={layer.id} className="rounded-2xl p-4 ring-1 ring-black/10">
                <div className="flex items-start gap-3">
                  <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${style.color}`}>
                    <Icon size={19} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <h2 className="font-medium">
                        <span className="mr-1.5 text-neutral-400">{i + 1}</span>
                        {layer.title}
                      </h2>
                      <span className="text-xs text-neutral-500">
                        {layer.facts.length} {layer.facts.length === 1 ? 'informação' : 'informações'}
                      </span>
                    </div>
                    <p className="mt-0.5 text-sm text-neutral-500">{layer.description}</p>
                    <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-neutral-100">
                      <div className={`h-full rounded-full ${style.bar} transition-all duration-700`} style={{ width: `${fill * 100}%` }} />
                    </div>
                    {layer.facts.length > 0 ? (
                      <ul className="mt-3 flex flex-wrap gap-1.5">
                        {layer.facts.map((f) => (
                          <li key={f} className="rounded-lg bg-neutral-50 px-2.5 py-1 text-sm text-neutral-700 ring-1 ring-black/5">
                            {f}
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <p className="mt-3 text-sm text-neutral-400">Ainda vazio. Conecte uma ferramenta ou converse com o agente.</p>
                    )}
                  </div>
                </div>
              </section>
            )
          })}
        </div>
      </div>
    </div>
  )
}
