import { Maximize2, SquarePen, X } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'
import type { KeyboardEvent as ReactKeyboardEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  PANEL_FRAME,
  hasMouse,
  safeContext,
  suggestionsFor,
  useIsDesktop,
  useKeyboardOpen,
  useVisibleArea,
} from '../lib/assistant'
import { composerPaused } from '../lib/meter'
import { EASE } from '../lib/motion'
import { screenPlaces } from '../lib/screens'
import type { MiraContext } from '../lib/screens'
import { useStore } from '../lib/store'
import { ChatThread } from './ChatThread'
import type { ChatThreadHandle, ThreadActivity } from './ChatThread'
import { MiraOrb } from './MiraOrb'

interface Props {
  /** O id do painel (o botão do robô aponta para ele). */
  id: string
  open: boolean
  /** Muda a cada vez que o painel abre: a etiqueta da tela volta (o × vale até fechar o painel ou trocar de tela). */
  openId: number
  /** De onde o dono chamou a Luvela: a etiqueta "Em Conexões" e o que vai junto de cada mensagem. */
  context: MiraContext | null
  onClose: () => void
  /** O que a conversa do painel está vivendo, para o robô do botão enquanto o painel está fechado. */
  onActivity: (activity: ThreadActivity) => void
  /** Abre a lista de avisos (o resumo da Luvela no começo do painel tem "Ver avisos"). */
  onOpenNotices: () => void
}

const NO_ACTIVITY: ThreadActivity = { waitingSince: null, failed: false, reply: null }
const FOCUSABLE = 'a[href], button, input, select, textarea, [tabindex]'
/** A saída leva 180 ms; passado isto, o painel some mesmo sem o fim da animação. */
const CLOSE_FALLBACK_MS = 400

function focusables(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
    (el) => el.tabIndex >= 0 && !el.hasAttribute('disabled') && !el.closest('[aria-hidden="true"], [inert], [hidden]'),
  )
}

/**
 * O painel da Luvela, aberto de qualquer tela. No computador, um painel lateral de 400 px que não bloqueia nada: a página
 * continua à vista (ao lado dela a partir de 1280 px; por cima, abaixo disso). No celular, a tela cheia, com o resto do
 * app parado atrás. Dentro, a mesma conversa do Chat, com a etiqueta da tela (com × para não usar), até 3 sugestões da
 * tela e "Abrir no Chat". Fechado, ele só some: a conversa, um rascunho e uma resposta a caminho continuam aqui.
 */
export function AssistantPanel({ id, open, openId, context, onClose, onActivity, onOpenNotices }: Props) {
  const { me, meter, watch } = useStore()
  const navigate = useNavigate()
  const desktop = useIsDesktop()
  const keyboard = useKeyboardOpen()
  // No celular, com o teclado aberto, o painel ocupa só a parte que aparece, para a caixa ficar acima do teclado.
  const area = useVisibleArea(open && !desktop && keyboard)
  const root = useRef<HTMLDivElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const conversation = useRef<ChatThreadHandle>(null)
  const [threadId, setThreadId] = useState<string | null>(null)
  const [started, setStarted] = useState(false)
  const [activity, setActivity] = useState<ThreadActivity>(NO_ACTIVITY)
  const [chipOffAt, setChipOffAt] = useState<string | null>(null)
  // Fechando, o painel fica na tela até a saída animada terminar, e então some (sem desmontar a conversa).
  const [closing, setClosing] = useState(false)
  const [wasOpen, setWasOpen] = useState(open)
  if (wasOpen !== open) {
    setWasOpen(open)
    setClosing(!open)
  }
  const visible = open || closing
  // Se a saída animada não chegar ao fim (aba em segundo plano, animações paradas), o painel some do mesmo jeito.
  useEffect(() => {
    if (!closing) return
    const id = setTimeout(() => setClosing(false), CLOSE_FALLBACK_MS)
    return () => clearTimeout(id)
  }, [closing])
  const latest = useRef({ desktop, onActivity })
  useEffect(() => {
    latest.current = { desktop, onActivity }
  })

  // Abriu: no computador com mouse, o cursor já vai para a caixa; no celular (o teclado cobriria a tela) e no teclado
  // do computador, o foco entra no painel.
  useEffect(() => {
    if (!open) return
    const box = root.current?.querySelector<HTMLTextAreaElement>('textarea')
    if (latest.current.desktop && hasMouse() && box) box.focus()
    else root.current?.focus()
  }, [open, openId])

  const place = context ? `${openId}:${context.screen}` : null
  const chip = context !== null && chipOffAt !== place
  const sendContext = chip && context ? safeContext(context) : undefined
  const waiting = activity.waitingSince !== null
  const fresh = threadId === null && !started
  const firstName = me?.user.name.trim().split(' ')[0]
  const notices = watch?.notices.length ?? 0
  // O mês encheu e a caixa virou o aviso: as sugestões de um toque (que mandam o pedido na hora) saem até a lua nova.
  const suggestions = composerPaused(meter) ? [] : suggestionsFor(context?.screen, me?.plan)

  const onKeyDown = (e: ReactKeyboardEvent<HTMLDivElement>) => {
    const el = root.current
    // Uma folha aberta por cima (conectar uma ferramenta) mora fora do painel: o Esc e o Tab dela não são daqui.
    if (!el || !(e.target instanceof Node) || !el.contains(e.target)) return
    if (e.key === 'Escape') {
      // Um menu aberto dentro do painel (o "+" da caixa) fecha primeiro; uma gravação em curso é cancelada primeiro
      // (pela própria caixa), e o painel só fecha no Esc seguinte.
      if (e.defaultPrevented || el.querySelector('[aria-expanded="true"], [data-capturing]')) return
      e.preventDefault()
      onClose()
      return
    }
    if (e.key !== 'Tab' || desktop) return
    // No celular o painel é a tela inteira: o Tab dá a volta dentro dele.
    const items = focusables(el)
    const first = items[0]
    const last = items[items.length - 1]
    const active = document.activeElement
    if (!first || !last) {
      e.preventDefault()
      el.focus()
    } else if (e.shiftKey && (active === first || active === el)) {
      e.preventDefault()
      last.focus()
    } else if (!e.shiftKey && active === last) {
      e.preventDefault()
      first.focus()
    }
  }

  const report = (next: ThreadActivity) => {
    setActivity(next)
    latest.current.onActivity(next)
  }

  const newConversation = () => {
    setThreadId(null)
    setStarted(false)
    heading.current?.focus()
  }

  const lead = fresh ? (
    <div className="px-4 pt-4">
      <p className="text-[15px] font-semibold">Oi{firstName ? `, ${firstName}` : ''}! Como posso ajudar?</p>
      {notices > 0 && watch?.brief && (
        <div className="mt-1">
          <p className="text-sm leading-relaxed text-mira-muted">{watch.brief}</p>
          <button
            type="button"
            onClick={onOpenNotices}
            className="inline-flex min-h-11 items-center text-sm font-semibold text-mira-blue hover:underline"
          >
            Ver avisos
          </button>
        </div>
      )}
      {suggestions.length > 0 && (
        <ul aria-label="Sugestões para esta tela" className="mt-3 flex flex-col items-start gap-2">
          {suggestions.map((s) => (
            <li key={s}>
              <button
                type="button"
                onClick={() => conversation.current?.send(s)}
                className="min-h-11 rounded-2xl bg-mira-bg px-3.5 py-2 text-left text-sm text-mira-ink ring-1 ring-black/5 transition-colors duration-200 ease-mira hover:bg-white hover:ring-mira-ink/25"
              >
                {s}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  ) : null

  return (
    <motion.div
      ref={root}
      id={id}
      role={desktop ? 'complementary' : 'dialog'}
      aria-modal={desktop ? undefined : true}
      aria-label="Luvela"
      tabIndex={-1}
      hidden={!visible}
      onKeyDown={onKeyDown}
      initial="closed"
      animate={open ? 'open' : 'closed'}
      variants={{
        open: { opacity: 1, x: 0, y: 0, transition: { duration: 0.28, ease: EASE } },
        closed: { opacity: 0, x: desktop ? 24 : 0, y: desktop ? 0 : 24, transition: { duration: 0.18, ease: EASE } },
      }}
      onAnimationComplete={(definition) => {
        if (definition === 'closed') setClosing(false)
      }}
      style={area ? { top: area.top, height: area.height, bottom: 'auto' } : undefined}
      className={`${visible ? 'flex' : 'hidden'} ${PANEL_FRAME}`}
    >
      {/* Uma <div>, não um <header>: dentro do painel lateral, um <header> vira um segundo "banner" da página. */}
      <div className="flex items-center gap-2 border-b border-slate-100 px-3 pb-1.5 pt-[max(0.375rem,env(safe-area-inset-top))] md:pt-1.5">
        {/* O robô da tela enquanto o painel está aberto (o do botão flutuante some): pisca e acompanha o ponteiro. */}
        <MiraOrb size={32} alive />
        {/* O nome da persona em texto, ao lado do robô aceso (não é o logo). */}
        <h2 ref={heading} tabIndex={-1} className="text-[15px] font-semibold focus:outline-none">
          Luvela
        </h2>
        {chip && context && (
          <span
            title="Eu levo em conta a tela em que você está"
            className="ml-1 inline-flex min-w-0 items-center gap-0.5 rounded-full bg-mira-ink/[.06] py-0.5 pl-2.5 pr-0.5 text-xs font-semibold text-mira-ink"
          >
            <span className="truncate">
              <span className="sr-only">Eu levo em conta onde você está: </span>
              {screenPlaces[context.screen]}
            </span>
            <button
              type="button"
              aria-label="Não usar esta tela"
              onClick={() => {
                setChipOffAt(place)
                heading.current?.focus()
              }}
              // O ::before invisível leva a área de toque a 44 px sem mudar o desenho da etiqueta.
              className="relative flex h-6 w-6 shrink-0 items-center justify-center rounded-full transition-colors before:absolute before:-inset-2.5 before:content-[''] hover:bg-mira-ink/10"
            >
              <X size={13} aria-hidden="true" />
            </button>
          </span>
        )}
        <span className="flex-1" />
        {threadId && (
          <>
            <HeaderButton icon={SquarePen} label="Nova conversa" disabled={waiting} onClick={newConversation} />
            <HeaderButton
              icon={Maximize2}
              label="Abrir no Chat"
              disabled={waiting}
              onClick={() => navigate(`/chat/${threadId}`)}
            />
          </>
        )}
        <HeaderButton icon={X} label="Fechar" onClick={onClose} />
      </div>

      <div className="min-h-0 flex-1 pb-[env(safe-area-inset-bottom)] md:pb-0">
        <ChatThread
          ref={conversation}
          threadId={threadId}
          context={sendContext}
          // Fechado (pelo ×, pelo Esc ou pela troca de tela), o painel só some: uma gravação em curso para na hora.
          active={open}
          compact
          lead={lead}
          onStart={() => setStarted(true)}
          onCreated={(t) => setThreadId(t.id)}
          onActivity={report}
        />
      </div>
    </motion.div>
  )
}

function HeaderButton({
  icon: Icon,
  label,
  disabled = false,
  onClick,
}: {
  icon: LucideIcon
  label: string
  disabled?: boolean
  onClick: () => void
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-600 transition-colors hover:bg-slate-100 hover:text-mira-ink disabled:pointer-events-none disabled:text-slate-300"
    >
      <Icon size={18} aria-hidden="true" />
    </button>
  )
}
