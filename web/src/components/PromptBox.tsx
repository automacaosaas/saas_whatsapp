import { ArrowUp, Link2, Mic, Plug, Plus, Receipt } from 'lucide-react'
import { AnimatePresence, MotionGlobalConfig, motion, useReducedMotion } from 'motion/react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { openDocumentUpload } from '../lib/events'
import { composerNotice, composerPaused, voicePaused } from '../lib/meter'
import { menuMotion } from '../lib/motion'
import { useStore } from '../lib/store'
import type { MessageVia, Transcription } from '../lib/types'
import { canRecord, formatClock, registerComposer, useVoice, voiceCopy, WARN_BEFORE_END_SECONDS } from '../lib/voice'
import { MoonGauge } from './MoonGauge'

const placeholders = [
  'Me peça para cobrar quem está com a mensalidade atrasada…',
  'Me peça para ler seu site e montar o cérebro da empresa…',
  'Me peça para lembrar os clientes 1 dia antes do horário…',
]

const DOCUMENTS_NOT_READY = 'Ainda não consigo receber notas por aqui.'

// No celular, focar sozinho abre o teclado por cima da tela; só focamos onde há mouse.
const hasMouse = () => window.matchMedia?.('(hover: hover) and (pointer: fine)').matches ?? false

/** O que vai junto do texto: `via: 'voice'` quando ele veio de um áudio do dono (a mensagem fica marcada "por voz"). */
export interface PromptSubmitOptions {
  via: MessageVia
}

/**
 * Um pedido pronto para a caixa (o "Escrever o pedido" dos Primeiros passos). `n` muda a cada toque: o mesmo pedido
 * tocado de novo volta para a caixa, e o que a pessoa já escreveu fica (o pedido entra depois dele).
 */
export interface PromptFill {
  text: string
  n: number
}

interface Props {
  /**
   * Recebe o texto já sem espaços nas pontas. Devolver `false` deixa o texto na caixa (não deu para enviar agora).
   * Um áudio que virou texto chega com `{ via: 'voice' }`; quem não usa o segundo argumento recebe só o texto.
   */
  onSubmit: (text: string, options?: PromptSubmitOptions) => boolean | void
  /** A Luvela ainda está respondendo: dá para escrever, mas o envio espera ela terminar. */
  busy?: boolean
  autoFocus?: boolean
  compact?: boolean
  /** Um pedido para pôr na caixa, sem enviar. */
  fill?: PromptFill | null
  /**
   * A caixa está à vista. Quando ela sai (o painel da Luvela fechou ou foi para trás de outra tela), uma gravação em curso
   * para na hora e nada é enviado: o microfone nunca fica ligado escondido.
   */
  active?: boolean
}

/** Junta um texto ao que já está na caixa, sem apagar o que a pessoa escreveu. */
const appendTo = (current: string, text: string) => (current.trim() ? `${current.trimEnd()} ${text}` : text)

const READ_SITE = 'Leia meu site: '

export function PromptBox({ onSubmit, busy = false, autoFocus, compact, fill = null, active = true }: Props) {
  const navigate = useNavigate()
  const { me, meter, refreshMeter } = useStore()
  const reduceMotion = Boolean(useReducedMotion()) || MotionGlobalConfig.skipAnimations
  const [text, setText] = useState('')
  const [ph, setPh] = useState(0)
  const [menu, setMenu] = useState(false)
  // Uma frase curta da Luvela sobre a caixa: "Confira o que eu entendi", "Ainda não consigo receber notas por aqui"...
  const [hint, setHint] = useState('')
  // O texto que um áudio pôs na caixa para conferir: enviado sem mudar, a mensagem ainda é "por voz".
  const [voiceDraft, setVoiceDraft] = useState<string | null>(null)
  const [recordable] = useState(canRecord)
  const box = useRef<HTMLDivElement>(null)
  const ref = useRef<HTMLTextAreaElement>(null)
  const add = useRef<HTMLButtonElement>(null)
  const mic = useRef<HTMLButtonElement>(null)
  const allow = useRef<HTMLButtonElement>(null)
  const level = useRef<HTMLSpanElement>(null)
  const latest = useRef({ onSubmit, busy })
  useLayoutEffect(() => {
    latest.current = { onSubmit, busy }
  })

  const voiceOn = Boolean(me?.voice?.enabled) && recordable
  const maxSeconds = me?.voice?.maxSeconds ?? 60

  /** O texto vai para a caixa e o foco também (com mouse; no celular, o teclado cobriria o que a pessoa vai conferir). */
  const putInBox = useCallback((value: string, note: string) => {
    setText((current) => appendTo(current, value))
    setHint(note)
    requestAnimationFrame(() => {
      if (hasMouse()) ref.current?.focus({ preventScroll: true })
    })
  }, [])

  const onText = useCallback(
    ({ text: said, confident }: Transcription) => {
      // O áudio conta no uso do mês (Áudios): a lua é buscada de novo.
      void refreshMeter()
      const value = said.trim()
      if (!value) return
      const { onSubmit: submitNow, busy: answering } = latest.current
      // Como um áudio do WhatsApp: vai direto. Duvidoso, ou com a Luvela ainda respondendo, o texto espera na caixa.
      if (confident && !answering && submitNow(value, { via: 'voice' }) !== false) {
        setHint('')
        return
      }
      setVoiceDraft(value)
      putInBox(value, answering ? voiceCopy.waitBusy : voiceCopy.check)
    },
    [putInBox, refreshMeter],
  )

  const voice = useVoice({
    enabled: voiceOn,
    maxSeconds,
    onText,
    onLevel: reduceMotion ? undefined : (value) => level.current?.style.setProperty('--voice-level', value.toFixed(3)),
  })
  const { phase } = voice
  const capturing = phase === 'starting' || phase === 'recording' || phase === 'full' || phase === 'sending'
  const pressed = phase === 'starting' || phase === 'recording' || phase === 'full'
  // O mês encheu (lib/meter.ts): fora da demonstração, o campo vira o aviso com a data de volta, e o "+" e o microfone
  // saem (uma gravação em curso termina antes). O que a pessoa escreveu fica guardado aqui e volta com a lua nova. Na
  // demonstração, a conversa nunca é pausada pela lua: só o microfone sai.
  const stopped = composerPaused(meter) && !capturing && phase !== 'intro'
  const showMic = voiceOn && (!voicePaused(meter) || capturing)

  // O pedido pronto entra depois do que já está na caixa (e não entra duas vezes); o foco vai para a caixa onde há mouse.
  useEffect(() => {
    if (!fill) return
    setText((current) => (current.includes(fill.text) ? current : appendTo(current, fill.text)))
    requestAnimationFrame(() => {
      if (hasMouse()) ref.current?.focus({ preventScroll: true })
    })
  }, [fill])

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
  }, [text, capturing, stopped])

  // "Corrigir" num balão por voz: o texto volta para esta caixa (a da mesma conversa).
  useEffect(
    () =>
      registerComposer({
        element: () => box.current,
        fill: (value) => {
          setVoiceDraft(null)
          putInBox(value, voiceCopy.correct)
        },
      }),
    [putInBox],
  )

  // Menu aberto fecha com Esc ou com um toque fora da caixa.
  useEffect(() => {
    if (!menu) return
    const onPointer = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setMenu(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      // Quem estava num item do menu volta para o "+" (o item some com o menu); quem estava em outro lugar fica lá.
      const inside = box.current?.contains(document.activeElement)
      setMenu(false)
      if (inside) add.current?.focus()
    }
    document.addEventListener('pointerdown', onPointer)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('pointerdown', onPointer)
      document.removeEventListener('keydown', onKey)
    }
  }, [menu])

  // Gravando, Esc cancela (o mesmo que "Cancelar"). Um Esc que já fechou outra coisa (o detalhe da lua) não cancela.
  const { cancel } = voice
  useEffect(() => {
    if (!capturing) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !e.defaultPrevented) cancel()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [capturing, cancel])

  // A caixa saiu da vista no meio da gravação: o microfone desliga e o áudio é descartado.
  useEffect(() => {
    if (!active && capturing) cancel()
  }, [active, capturing, cancel])

  // O foco acompanha a troca de botões: a frase da primeira vez recebe o foco, e o microfone volta a tê-lo quando a
  // barra de gravação some. Quem está em outro lugar da tela não é puxado.
  const shown = useRef(phase)
  useLayoutEffect(() => {
    const before = shown.current
    shown.current = phase
    if (before === phase) return
    const active = document.activeElement
    if (active && active !== document.body && !box.current?.contains(active)) return
    if (phase === 'intro') allow.current?.focus({ preventScroll: true })
    else if (phase === 'idle' || (before === 'intro' && phase === 'starting')) mic.current?.focus({ preventScroll: true })
  }, [phase])

  const submit = () => {
    const value = text.trim()
    if (!value || busy || stopped) return
    const options: PromptSubmitOptions | undefined = voiceDraft !== null && value === voiceDraft ? { via: 'voice' } : undefined
    // O texto só sai da caixa quando o envio foi aceito; senão a pessoa não perde o que escreveu.
    if ((options ? onSubmit(value, options) : onSubmit(value)) !== false) {
      setText('')
      setHint('')
      setVoiceDraft(null)
    }
  }

  const tapMic = () => {
    setHint('')
    setMenu(false)
    voice.tap()
  }

  const remaining = Math.max(0, Math.ceil(maxSeconds - voice.seconds))
  const notice = stopped && meter ? composerNotice(meter) : null

  return (
    <div
      ref={box}
      // data-composer: a Íris não deixa o balão de primeira vez em cima de uma caixa. data-capturing: com uma gravação
      // em curso, o primeiro Esc é dela (cancela), não do painel em volta. A caixa mede a própria largura (a lua encurta
      // o rótulo numa caixa estreita) e fica por cima do que vem depois enquanto o detalhe da lua está aberto.
      data-composer=""
      data-capturing={capturing ? '' : undefined}
      className="relative w-full rounded-[28px] bg-white p-3 shadow-float ring-1 ring-black/5 transition-shadow duration-200 [container-type:inline-size] focus-within:ring-2 focus-within:ring-mira-blue has-[[data-moon-open]]:z-10"
    >
      {notice ? (
        // O mês encheu: o aviso no lugar do campo (texto normal, não erro), com a mesma altura dele.
        <p
          data-testid="composer-paused"
          className={`px-2 text-[15px] leading-relaxed text-mira-ink ${compact ? 'min-h-11 py-[9px]' : 'min-h-[58px] pt-1.5'}`}
        >
          {notice.text}
          {notice.link && (
            <>
              {' '}
              <Link to={notice.link.to} className="font-semibold text-mira-blue hover:underline">
                {notice.link.label}
              </Link>
            </>
          )}
        </p>
      ) : phase === 'intro' ? (
        <div className="px-2 pt-1.5">
          <p className="text-[15px] leading-relaxed text-mira-ink">{voiceCopy.intro}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button ref={allow} type="button" onClick={voice.allow} className="btn-primary min-h-11 px-5 text-sm">
              Usar o microfone
            </button>
            <button type="button" onClick={voice.notNow} className="btn-secondary min-h-11 px-5 text-sm">
              Agora não
            </button>
          </div>
        </div>
      ) : capturing ? (
        <div className={`flex items-center gap-2.5 px-2 pt-1.5 ${compact ? 'min-h-10' : 'min-h-16'}`}>
          {phase === 'sending' ? (
            <span className="flex shrink-0 items-center gap-1" aria-hidden="true">
              {[0, 1, 2].map((i) => (
                <motion.span
                  key={i}
                  className="h-1.5 w-1.5 rounded-full bg-mira-blue"
                  animate={reduceMotion ? undefined : { y: [0, -3, 0], opacity: [0.35, 1, 0.35] }}
                  transition={{ duration: 0.9, repeat: Infinity, delay: i * 0.15, ease: 'easeInOut' }}
                />
              ))}
            </span>
          ) : (
            <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-mira-green" aria-hidden="true" />
          )}
          {/* O leitor de tela ouve cada momento pela região de status lá embaixo; aqui fica só o tempo para ele. */}
          <span aria-hidden="true" className="min-w-0 text-[15px] font-medium text-mira-ink">
            {phase === 'starting'
              ? voiceCopy.starting
              : phase === 'sending'
                ? voiceCopy.sending
                : phase === 'full'
                  ? 'Chegou ao máximo'
                  : 'Gravando'}
          </span>
          {(phase === 'recording' || phase === 'full') && (
            <span className="text-[15px] tabular-nums text-mira-muted">
              <span className="sr-only">Tempo gravado: </span>
              {formatClock(voice.seconds)}
            </span>
          )}
          {phase === 'recording' && remaining <= WARN_BEFORE_END_SECONDS && (
            <span aria-hidden="true" className="text-xs font-medium text-luvela-atencao-texto">
              Faltam {remaining} s
            </span>
          )}
        </div>
      ) : (
        <textarea
          ref={ref}
          autoFocus={autoFocus && hasMouse()}
          rows={compact ? 1 : 2}
          value={text}
          onChange={(e) => {
            setText(e.target.value)
            if (voice.problem && !voice.problem.retry) voice.dismiss()
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              submit()
            }
          }}
          placeholder={compact ? 'Escreva para a Luvela…' : placeholders[ph]}
          aria-label="Mensagem para a Luvela"
          // Compacta, a caixa de uma linha ainda tem 44 px de altura para o dedo (a linha fica no meio).
          className={`w-full resize-none bg-transparent px-2 text-[16px] leading-relaxed text-mira-ink placeholder:text-slate-400 focus:outline-none ${
            compact ? 'min-h-11 py-[9px]' : 'pt-1.5'
          }`}
        />
      )}

      {phase === 'full' && (
        <p aria-hidden="true" className="px-2 pt-1 text-xs text-mira-muted">
          {voiceCopy.fullHint(maxSeconds)}
        </p>
      )}
      {!capturing && !stopped && phase !== 'intro' && voice.problem && (
        <div role="alert" className="flex flex-wrap items-center gap-x-3 px-2 pt-1 text-sm text-luvela-atencao-texto">
          <span>{voice.problem.message}</span>
          {voice.problem.retry && (
            <>
              <button type="button" onClick={voice.retry} className="inline-flex min-h-11 items-center font-semibold underline">
                Tentar de novo
              </button>
              <button type="button" onClick={voice.dismiss} className="inline-flex min-h-11 items-center font-medium underline">
                Descartar o áudio
              </button>
            </>
          )}
        </div>
      )}
      {!capturing && !stopped && phase !== 'intro' && !voice.problem && hint && (
        <p role="status" className="px-2 pt-1 text-xs text-mira-muted">
          {hint}
        </p>
      )}

      <div className="mt-1 flex items-center justify-between gap-2">
        <div className="relative">
          {capturing ? (
            <button
              type="button"
              onClick={voice.cancel}
              className="inline-flex min-h-11 items-center rounded-full px-4 text-sm font-medium text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-100 hover:text-mira-ink"
            >
              Cancelar
            </button>
          ) : stopped ? null : (
            <>
              <button
                ref={add}
                type="button"
                onClick={() => setMenu(!menu)}
                className="flex h-11 w-11 items-center justify-center rounded-full text-slate-600 transition-colors hover:bg-slate-100 hover:text-mira-ink"
                aria-label="Adicionar"
                aria-expanded={menu}
              >
                <Plus size={20} />
              </button>
              <AnimatePresence>
                {menu && (
                  <motion.div
                    {...menuMotion}
                    className="absolute bottom-12 left-0 z-20 w-64 origin-bottom-left rounded-2xl bg-white p-1.5 shadow-float ring-1 ring-black/5"
                  >
                    <MenuItem
                      icon={<Link2 size={16} />}
                      label="Pedir para ler meu site"
                      onClick={() => {
                        // Com algo já escrito, o pedido entra numa linha nova embaixo (nada do que a pessoa escreveu se perde).
                        setText((t) => (t.includes(READ_SITE.trim()) ? t : t.trim() ? `${t.trimEnd()}\n${READ_SITE}` : READ_SITE))
                        setMenu(false)
                        ref.current?.focus()
                      }}
                    />
                    <MenuItem
                      icon={<Receipt size={16} />}
                      label="Enviar nota ou recibo"
                      onClick={() => {
                        setMenu(false)
                        // Ainda dentro do toque: quem cuida das notas pode abrir o seletor de arquivos.
                        setHint(openDocumentUpload() ? '' : DOCUMENTS_NOT_READY)
                      }}
                    />
                    <MenuItem
                      icon={<Plug size={16} />}
                      label="Conectar uma ferramenta"
                      onClick={() => {
                        setMenu(false)
                        navigate('/conexoes')
                      }}
                    />
                  </motion.div>
                )}
              </AnimatePresence>
            </>
          )}
        </div>
        {/* Lua · microfone · enviar. O detalhe da lua se posiciona por este grupo (a borda direita com a da caixa). */}
        <div className="relative flex items-center gap-1.5">
          <MoonGauge compact={capturing} active={active} />
          {showMic && (
            <button
              ref={mic}
              type="button"
              onClick={tapMic}
              disabled={phase === 'sending'}
              aria-label="Gravar áudio"
              aria-pressed={pressed}
              className={`relative flex h-11 w-11 shrink-0 items-center justify-center rounded-full transition-colors disabled:opacity-50 ${
                pressed ? 'text-white' : 'text-slate-600 hover:bg-slate-100 hover:text-mira-ink'
              }`}
            >
              {pressed && (
                <>
                  {/* O halo anil-noite cresce com o volume da voz (parado para quem prefere menos movimento). */}
                  <span
                    ref={level}
                    aria-hidden="true"
                    className="brand-gradient absolute -inset-1 rounded-full opacity-40 transition-transform duration-100 ease-out motion-reduce:transition-none"
                    style={{ transform: 'scale(calc(1 + var(--voice-level, 0) * 0.35))' }}
                  />
                  {/* O microfone gravando: noite liso, com o ícone branco por cima (17:1). */}
                  <span aria-hidden="true" className="absolute inset-0 rounded-full bg-mira-ink" />
                </>
              )}
              <Mic size={20} className="relative" aria-hidden="true" />
            </button>
          )}
          <button
            type="button"
            onClick={capturing ? voice.send : submit}
            disabled={capturing ? phase === 'starting' || phase === 'sending' : !text.trim() || busy || stopped}
            aria-label="Enviar"
            className={capturing ? 'btn-primary h-11 px-5 text-sm' : 'btn-primary h-11 w-11'}
          >
            {capturing ? (
              <>
                Enviar <ArrowUp size={16} aria-hidden="true" />
              </>
            ) : (
              <ArrowUp size={18} />
            )}
          </button>
        </div>
      </div>
      {voiceOn && (
        <p role="status" className="sr-only">
          {voice.announcement}
        </p>
      )}
    </div>
  )
}

function MenuItem({ icon, label, onClick }: { icon: ReactNode; label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex min-h-11 w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm transition-colors hover:bg-slate-50"
    >
      <span className="text-mira-ink">{icon}</span>
      {label}
    </button>
  )
}
