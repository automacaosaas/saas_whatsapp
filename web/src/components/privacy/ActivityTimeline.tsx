import { Settings2, User } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api } from '../../lib/api'
import { timeAgo } from '../../lib/time'
import type { ActivityItem, Actor } from '../../lib/types'
import { Logo } from '../Logo'

// Começa curto e cresce em "Ver mais" até o máximo que o servidor devolve.
const FIRST_PAGE = 10
const STEP = 20
const MAX = 200

const actorName: Record<Actor, string> = { owner: 'Você', agent: 'Luvela', system: 'Sistema' }

function ActorIcon({ actor }: { actor: Actor }) {
  if (actor === 'agent') {
    return (
      // O símbolo em noite, num círculo de luar (o mesmo tamanho dos ícones de Você e do Sistema).
      <span
        aria-hidden="true"
        className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-luvela-luar text-mira-ink"
      >
        <Logo kind="symbol" size={20} label={null} />
      </span>
    )
  }
  const Icon = actor === 'owner' ? User : Settings2
  return (
    <span
      aria-hidden="true"
      className={`relative flex h-9 w-9 shrink-0 items-center justify-center rounded-full ${
        actor === 'owner' ? 'bg-mira-ink text-white' : 'bg-slate-100 text-slate-500'
      }`}
    >
      <Icon size={16} />
    </span>
  )
}

/** Histórico: o que você, a Luvela e o sistema fizeram, do mais novo para o mais antigo. Muda `version` para recarregar. */
export function ActivityTimeline({ version }: { version: number }) {
  const [limit, setLimit] = useState(FIRST_PAGE)
  const [items, setItems] = useState<ActivityItem[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [loading, setLoading] = useState(true)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let alive = true
    setLoading(true)
    api
      .activity(limit)
      .then((res) => {
        if (!alive) return
        setItems(res.items)
        setFailed(false)
      })
      .catch(() => alive && setFailed(true))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [limit, version, attempt])

  const retry = (
    <button type="button" onClick={() => setAttempt((n) => n + 1)} className="min-h-11 font-semibold text-mira-blue underline">
      Tentar de novo
    </button>
  )

  if (failed && !items) {
    return (
      <p className="text-sm text-mira-muted">
        Não consegui carregar o histórico agora. {retry}
      </p>
    )
  }
  if (!items) return <p className="text-sm text-mira-muted">Carregando o histórico…</p>
  if (items.length === 0) return <p className="text-sm text-mira-muted">Ainda não há nada no histórico.</p>

  // Depois de um "Ver mais" que falhou, o pedaço maior ainda não chegou: em vez do botão sumir, avisa e tenta de novo.
  const moreFailed = failed && !loading && items.length < limit
  const more = !moreFailed && items.length === limit && limit < MAX

  return (
    <>
      <ol className="space-y-1">
        {items.map((item, i) => {
          const when = new Date(item.createdAt)
          return (
            <li key={item.id} className="relative flex gap-3 pb-3">
              {/* Linha do tempo ligando os ícones. */}
              {i < items.length - 1 && <span aria-hidden="true" className="absolute -bottom-1 left-[17.5px] top-10 w-px bg-slate-200" />}
              <ActorIcon actor={item.actor} />
              <div className="min-w-0 flex-1 pt-1">
                <p className="text-sm leading-snug">{item.summary}</p>
                <p className="mt-0.5 text-xs text-mira-muted">
                  {actorName[item.actor] ?? actorName.system} ·{' '}
                  <time dateTime={item.createdAt} title={when.toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })}>
                    {timeAgo(when)}
                  </time>
                </p>
              </div>
            </li>
          )
        })}
      </ol>
      {more && (
        <button
          type="button"
          onClick={() => setLimit((n) => Math.min(n + STEP, MAX))}
          disabled={loading}
          className="btn-secondary mt-1 min-h-11 px-5 text-sm"
        >
          {loading ? 'Carregando…' : 'Ver mais'}
        </button>
      )}
      {moreFailed && (
        <p role="alert" className="mt-1 text-sm text-mira-muted">
          Não consegui carregar mais agora. {retry}
        </p>
      )}
    </>
  )
}
