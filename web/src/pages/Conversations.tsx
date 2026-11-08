import { ArrowLeft, Bot, ChevronLeft, Hand, MessageSquarePlus, Send, Sparkles, Video, Phone } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Avatar } from '../components/ui'
import { customerSamples, replyToCustomer } from '../lib/agent'
import { useStore } from '../lib/store'
import type { Conversation } from '../lib/types'

export function Conversations() {
  const { conversations, connectors, markRead } = useStore()
  const [params, setParams] = useSearchParams()
  const selectedId = params.get('c')
  const selected = conversations.find((c) => c.id === selectedId)
  const whatsappOn = connectors.find((c) => c.id === 'whatsapp')?.connected

  useEffect(() => {
    if (selected && selected.unread > 0) markRead(selected.id)
  }, [selected, markRead])

  return (
    <div className="flex h-full">
      {/* Lista de conversas */}
      <aside
        className={`w-full shrink-0 flex-col border-r border-neutral-100 md:flex md:w-80 ${selected ? 'hidden' : 'flex'}`}
      >
        <div className="px-5 pb-3 pt-5">
          <h1 className="text-xl font-semibold tracking-tight">Conversas</h1>
          <p className="mt-0.5 text-sm text-neutral-500">O agente atende. Você assume quando quiser.</p>
        </div>
        {!whatsappOn && (
          <Link
            to="/conectores"
            className="mx-4 mb-3 rounded-2xl bg-emerald-50 p-3 text-sm text-emerald-900 ring-1 ring-emerald-100"
          >
            <span className="font-medium">Exemplo de demonstração.</span> Conecte o WhatsApp para ver as conversas reais
            da sua empresa →
          </Link>
        )}
        <div className="scrollbar-thin flex-1 overflow-y-auto px-2 pb-4">
          {conversations.map((c) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setParams({ c: c.id })}
              className={`flex w-full gap-3 rounded-2xl p-3 text-left transition ${
                c.id === selectedId ? 'bg-neutral-100' : 'hover:bg-neutral-50'
              }`}
            >
              <Avatar name={c.name} color={c.color} />
              <span className="min-w-0 flex-1">
                <span className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm font-medium">{c.name}</span>
                  <span className="shrink-0 text-xs text-neutral-400">{c.messages.at(-1)?.time}</span>
                </span>
                <span className="mt-0.5 flex items-center gap-2">
                  <span className="min-w-0 flex-1 truncate text-sm text-neutral-500">{c.messages.at(-1)?.text}</span>
                  {c.unread > 0 && (
                    <span className="rounded-full bg-emerald-500 px-1.5 text-xs font-semibold text-white">{c.unread}</span>
                  )}
                </span>
                <span className="mt-1.5 flex gap-1.5">
                  <ControlBadge control={c.control} />
                  <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-[11px] text-neutral-600">{c.tag}</span>
                </span>
              </span>
            </button>
          ))}
        </div>
      </aside>

      {/* Celular */}
      {selected ? (
        <PhoneView conversation={selected} onBack={() => setParams({})} />
      ) : (
        <div className="hidden flex-1 flex-col items-center justify-center gap-3 text-center md:flex">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-neutral-100 text-neutral-400">
            <MessageSquarePlus size={26} />
          </span>
          <p className="text-[15px] font-medium">Escolha uma conversa</p>
          <p className="max-w-xs text-sm text-neutral-500">
            Você vê exatamente o que o cliente vê no celular dele, e pode assumir a conversa a qualquer momento.
          </p>
        </div>
      )}
    </div>
  )
}

function ControlBadge({ control }: { control: Conversation['control'] }) {
  return control === 'agent' ? (
    <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
      <Bot size={11} /> Agente
    </span>
  ) : (
    <span className="flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
      <Hand size={11} /> Você
    </span>
  )
}

function PhoneView({ conversation: c, onBack }: { conversation: Conversation; onBack: () => void }) {
  const { me, setControl, sendAsHuman, receiveFromCustomer } = useStore()
  const [text, setText] = useState('')
  const bottom = useRef<HTMLDivElement>(null)
  const isAgent = c.control === 'agent'
  const lastCustomer = [...c.messages].reverse().find((m) => m.from === 'customer')
  const suggestion = !isAgent && lastCustomer ? replyToCustomer(lastCustomer.text, me?.company.name ?? 'a gente') : null

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' })
  }, [c.messages.length])

  const send = () => {
    const value = text.trim()
    if (!value || isAgent) return
    sendAsHuman(c.id, value)
    setText('')
  }

  const simulate = () => receiveFromCustomer(c.id, customerSamples[Math.floor(Math.random() * customerSamples.length)])

  return (
    <div className="scrollbar-thin flex min-w-0 flex-1 flex-col items-center overflow-y-auto bg-neutral-50/60 px-4 py-5">
      <div className="mb-4 flex w-full max-w-[380px] items-center justify-between gap-2">
        <button
          type="button"
          onClick={onBack}
          className="flex items-center gap-1 rounded-lg p-1.5 text-sm text-neutral-600 hover:bg-neutral-100 md:hidden"
        >
          <ArrowLeft size={16} /> Voltar
        </button>

        {/* Quem está no controle */}
        <div className="flex rounded-full bg-white p-1 shadow-soft ring-1 ring-black/5">
          <button
            type="button"
            onClick={() => setControl(c.id, 'agent')}
            className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
              isAgent ? 'bg-emerald-500 text-white' : 'text-neutral-500 hover:text-neutral-800'
            }`}
          >
            <Bot size={15} /> Agente
          </button>
          <button
            type="button"
            onClick={() => setControl(c.id, 'human')}
            className={`flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
              !isAgent ? 'bg-neutral-900 text-white' : 'text-neutral-500 hover:text-neutral-800'
            }`}
          >
            <Hand size={15} /> Manual
          </button>
        </div>

        <button
          type="button"
          onClick={simulate}
          className="rounded-full px-3 py-1.5 text-xs font-medium text-neutral-500 ring-1 ring-neutral-200 hover:bg-white"
          title="Simula uma mensagem chegando do cliente"
        >
          Simular cliente
        </button>
      </div>

      {/* Moldura do celular */}
      <div className="w-full max-w-[380px] rounded-[44px] bg-neutral-900 p-2.5 shadow-float">
        <div className="relative flex h-[min(720px,calc(100vh-170px))] min-h-[520px] flex-col overflow-hidden rounded-[36px] bg-white">
          <div className="absolute left-1/2 top-2 z-10 h-6 w-24 -translate-x-1/2 rounded-full bg-neutral-900" />
          <div className="flex items-center gap-2 bg-[#008069] px-3 pb-2.5 pt-10 text-white">
            <ChevronLeft size={22} />
            <Avatar name={c.name} color={c.color} />
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[15px] font-medium">{c.name}</span>
              <span className="block text-xs text-white/75">{c.phone}</span>
            </span>
            <Video size={19} />
            <Phone size={17} className="ml-3" />
          </div>

          <div className="phone-wallpaper scrollbar-thin flex flex-1 flex-col gap-1.5 overflow-y-auto px-3 py-3">
            <span className="mx-auto mb-1 rounded-md bg-white/90 px-2 py-0.5 text-[11px] text-neutral-500 shadow-sm">Hoje</span>
            {c.messages.map((m) => {
              const mine = m.from !== 'customer'
              return (
                <div
                  key={m.id}
                  className={`max-w-[82%] animate-fade-up rounded-lg px-2.5 pb-1 pt-1.5 text-[14px] leading-snug shadow-sm ${
                    mine ? 'self-end rounded-tr-none bg-[#d9fdd3]' : 'self-start rounded-tl-none bg-white'
                  }`}
                >
                  {mine && (
                    <span
                      className={`mb-0.5 flex items-center gap-1 text-[11px] font-medium ${
                        m.from === 'agent' ? 'text-emerald-700' : 'text-neutral-600'
                      }`}
                    >
                      {m.from === 'agent' ? <Sparkles size={10} /> : <Hand size={10} />}
                      {m.from === 'agent' ? 'Agente' : 'Você'}
                    </span>
                  )}
                  {m.text}
                  <span className="ml-2 inline-block translate-y-0.5 text-[10px] text-neutral-500">{m.time}</span>
                </div>
              )
            })}
            <div ref={bottom} />
          </div>

          {isAgent ? (
            <div className="border-t border-neutral-100 bg-white p-3">
              <p className="mb-2 flex items-center gap-1.5 text-xs text-neutral-500">
                <Bot size={13} className="text-emerald-600" />
                O agente está respondendo esta conversa.
              </p>
              <button
                type="button"
                onClick={() => setControl(c.id, 'human')}
                className="w-full rounded-full bg-neutral-900 py-2.5 text-sm font-medium text-white"
              >
                Assumir conversa
              </button>
            </div>
          ) : (
            <div className="bg-[#f0f2f5] p-2">
              {suggestion && (
                <button
                  type="button"
                  onClick={() => setText(suggestion)}
                  className="mb-2 flex w-full items-start gap-1.5 rounded-xl bg-white px-3 py-2 text-left text-xs text-neutral-600 ring-1 ring-black/5 hover:bg-neutral-50"
                >
                  <Sparkles size={13} className="mt-0.5 shrink-0 text-emerald-600" />
                  <span>
                    <span className="font-medium text-neutral-800">Sugestão do agente: </span>
                    {suggestion}
                  </span>
                </button>
              )}
              <div className="flex items-end gap-2">
                <input
                  value={text}
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && send()}
                  placeholder="Mensagem"
                  aria-label="Mensagem para o cliente"
                  className="min-w-0 flex-1 rounded-full bg-white px-4 py-2.5 text-[15px] focus:outline-none"
                />
                <button
                  type="button"
                  onClick={send}
                  aria-label="Enviar"
                  className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[#00a884] text-white"
                >
                  <Send size={17} />
                </button>
              </div>
              <button
                type="button"
                onClick={() => setControl(c.id, 'agent')}
                className="mt-2 w-full text-center text-xs font-medium text-emerald-700"
              >
                Devolver para o agente
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
