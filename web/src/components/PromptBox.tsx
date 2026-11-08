import { ArrowUp, Check, ChevronDown, Link2, Plug, Plus } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { useStore } from '../lib/store'
import type { AgentMode } from '../lib/types'

const modes: Record<AgentMode, { label: string; hint: string }> = {
  auto: { label: 'Agente cuida', hint: 'Ele executa e você acompanha' },
  suggest: { label: 'Só sugerir', hint: 'Ele propõe e espera você' },
}

const placeholders = [
  'Peça ao agente para cobrar quem está com a mensalidade atrasada…',
  'Peça ao agente para ler seu site e montar o cérebro da empresa…',
  'Peça ao agente para lembrar os clientes 1 dia antes do horário…',
  'Peça ao agente para responder as avaliações do Google…',
]

interface Props {
  onSubmit: (text: string) => void
  autoFocus?: boolean
  compact?: boolean
  initial?: string
}

export function PromptBox({ onSubmit, autoFocus, compact, initial = '' }: Props) {
  const { state, setMode } = useStore()
  const navigate = useNavigate()
  const [text, setText] = useState(initial)
  const [ph, setPh] = useState(0)
  const [menu, setMenu] = useState<'plus' | 'mode' | null>(null)
  const ref = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    setText(initial)
  }, [initial])

  useEffect(() => {
    if (compact) return
    const id = setInterval(() => setPh((p) => (p + 1) % placeholders.length), 3500)
    return () => clearInterval(id)
  }, [compact])

  useEffect(() => {
    const el = ref.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`
  }, [text])

  const submit = () => {
    const value = text.trim()
    if (!value) return
    onSubmit(value)
    setText('')
  }

  return (
    <div className="relative w-full rounded-[28px] bg-white p-3 shadow-float ring-1 ring-black/5">
      <textarea
        ref={ref}
        autoFocus={autoFocus}
        rows={compact ? 1 : 2}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            submit()
          }
        }}
        placeholder={compact ? 'Escreva para o agente…' : placeholders[ph]}
        aria-label="Mensagem para o agente"
        className="w-full resize-none bg-transparent px-2 pt-1.5 text-[16px] leading-relaxed text-neutral-900 placeholder:text-neutral-400 focus:outline-none"
      />
      <div className="mt-1 flex items-center justify-between">
        <div className="relative">
          <button
            type="button"
            onClick={() => setMenu(menu === 'plus' ? null : 'plus')}
            className="flex h-9 w-9 items-center justify-center rounded-full text-neutral-600 hover:bg-neutral-100"
            aria-label="Adicionar"
          >
            <Plus size={20} />
          </button>
          {menu === 'plus' && (
            <div className="absolute bottom-11 left-0 z-20 w-60 animate-fade-up rounded-2xl bg-white p-1.5 shadow-float ring-1 ring-black/5">
              <MenuItem
                icon={<Link2 size={16} />}
                label="Colar link do site"
                onClick={() => {
                  setText((t) => (t ? `${t} ` : 'Leia meu site: '))
                  setMenu(null)
                  ref.current?.focus()
                }}
              />
              <MenuItem icon={<Plug size={16} />} label="Conectar uma ferramenta" onClick={() => navigate('/conectores')} />
            </div>
          )}
        </div>
        <div className="flex items-center gap-1">
          <div className="relative">
            <button
              type="button"
              onClick={() => setMenu(menu === 'mode' ? null : 'mode')}
              className="flex items-center gap-1 rounded-full px-3 py-1.5 text-sm font-medium text-neutral-700 hover:bg-neutral-100"
            >
              {modes[state.mode].label}
              <ChevronDown size={15} />
            </button>
            {menu === 'mode' && (
              <div className="absolute bottom-11 right-0 z-20 w-64 animate-fade-up rounded-2xl bg-white p-1.5 shadow-float ring-1 ring-black/5">
                {(Object.keys(modes) as AgentMode[]).map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => {
                      setMode(m)
                      setMenu(null)
                    }}
                    className="flex w-full items-start gap-2 rounded-xl px-3 py-2 text-left hover:bg-neutral-100"
                  >
                    <span className="mt-0.5 w-4">{state.mode === m && <Check size={16} />}</span>
                    <span>
                      <span className="block text-sm font-medium">{modes[m].label}</span>
                      <span className="block text-xs text-neutral-500">{modes[m].hint}</span>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={submit}
            disabled={!text.trim()}
            aria-label="Enviar"
            className="flex h-9 w-9 items-center justify-center rounded-full bg-neutral-900 text-white transition disabled:bg-neutral-200 disabled:text-neutral-400"
          >
            <ArrowUp size={18} />
          </button>
        </div>
      </div>
    </div>
  )
}

function MenuItem({ icon, label, onClick }: { icon: ReactNode; label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm hover:bg-neutral-100"
    >
      <span className="text-neutral-500">{icon}</span>
      {label}
    </button>
  )
}
