import { AnimatePresence, motion } from 'motion/react'
import { useId, useLayoutEffect, useRef, useState } from 'react'
import type { RefObject } from 'react'
import { useLocation } from 'react-router-dom'
import { showsLauncher, useAppInert, useIsDesktop, useKeyboardOpen, useSeenFlag } from '../lib/assistant'
import type { IrisState } from '../lib/iris'
import { EASE } from '../lib/motion'
import { screenFromPath } from '../lib/screens'
import type { Me } from '../lib/types'
import { MiraOrb } from './MiraOrb'

/** O balão de primeira vez já foi visto neste aparelho. */
export const HINT_KEY = 'mira-floating-hint-v1'

/** O robô dentro do botão (o botão tem 52 px no celular e 56 no computador). */
const ROBOT_PHONE = 42
const ROBOT_DESKTOP = 46

const overlaps = (a: DOMRect, b: DOMRect) => a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top

/**
 * O balão está em cima de uma caixa de mensagem da tela (a de Rotinas, no celular)? Aí ele espera, escondido, até a
 * caixa sair de baixo dele (a pessoa rolar a tela) ou o dono ir para outra tela: um balão nunca tapa onde se escreve.
 */
function useHintCovers(hint: RefObject<HTMLElement | null>, on: boolean, where: string): boolean {
  const [covers, setCovers] = useState(false)
  useLayoutEffect(() => {
    if (!on) return
    const check = () => {
      const box = hint.current?.getBoundingClientRect()
      if (!box || box.width === 0) return
      const boxes = Array.from(document.querySelectorAll('main [data-composer]'), (el) => el.getBoundingClientRect())
      setCovers(boxes.some((composer) => composer.width > 0 && overlaps(composer, box)))
    }
    check()
    // A tela pode chegar depois do balão (ela vem sob demanda) ou mudar de altura: confere de novo, uma vez por quadro.
    let frame = 0
    const later = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(check)
    }
    const main = document.querySelector('main')
    const observer = typeof MutationObserver === 'function' ? new MutationObserver(later) : null
    if (main) observer?.observe(main, { childList: true, subtree: true })
    window.addEventListener('resize', later)
    // A rolagem acontece dentro da tela (não na janela): escuta na captura.
    document.addEventListener('scroll', later, true)
    return () => {
      cancelAnimationFrame(frame)
      observer?.disconnect()
      window.removeEventListener('resize', later)
      document.removeEventListener('scroll', later, true)
    }
  }, [hint, on, where])
  return on && covers
}

interface Props {
  me: Me | null
  /** O painel está aberto: o robô passa para o cabeçalho dele (um robô vivo por tela). */
  panelOpen: boolean
  /** Outro motivo para sumir agora (a folha de avisos aberta, a conversa em tela cheia no celular). */
  hidden?: boolean
  state: IrisState
  /** Avisos abertos, no número do robô. */
  count: number
  /** O nome do botão: "Falar com a Luvela" e o estado ("· 2 avisos"). */
  label: string
  /** O que muda e merece ser dito (pronto, não deu). Fica numa região `role="status"`. */
  status: string
  /** O id do painel que o botão abre. */
  panelId: string
  onOpen: () => void
  /** O botão do robô, para quem precisa devolver o foco a ele (o painel, ao fechar). */
  buttonRef?: RefObject<HTMLButtonElement | null>
}

/**
 * O robô da Luvela flutuando no canto da tela (a "Íris" do app): o jeito de chamar a Luvela de qualquer lugar. Some no
 * Início e no Chat (eles já têm a caixa de mensagem), com o teclado aberto, com uma folha aberta e com o painel aberto.
 * Na primeira vez, um balão explica para que ela serve.
 */
export function AssistantLauncher({
  me,
  panelOpen,
  hidden = false,
  state,
  count,
  label,
  status,
  panelId,
  onOpen,
  buttonRef,
}: Props) {
  const { pathname } = useLocation()
  const desktop = useIsDesktop()
  const keyboard = useKeyboardOpen()
  const sheet = useAppInert()
  const [hintSeen, markHintSeen] = useSeenFlag(HINT_KEY)
  const hintId = useId()
  const ownButton = useRef<HTMLButtonElement>(null)
  const hint = useRef<HTMLDivElement>(null)
  const button = buttonRef ?? ownButton
  const here = showsLauncher(screenFromPath(pathname))
  const visible = here && !panelOpen && !hidden && !keyboard && !sheet
  const showHint = visible && !hintSeen
  const hintWaits = useHintCovers(hint, showHint, pathname)
  // O microfone só existe com a transcrição ligada (`GET /me`): sem ela, o balão não promete áudio.
  const voice = me?.voice?.enabled === true

  return (
    <>
      <AnimatePresence>
        {visible && (
          <motion.div
            key="launcher"
            // No celular, 16 px acima da barra de abas (a área segura de baixo já fica com ela); no computador, a 24 px
            // das bordas da área de conteúdo.
            className="pointer-events-none absolute bottom-4 right-[max(1rem,env(safe-area-inset-right))] z-30 flex flex-col items-end gap-2 md:bottom-6 md:right-6"
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1, transition: { duration: 0.25, ease: EASE } }}
            exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.15, ease: EASE } }}
          >
            {showHint && (
              <div
                ref={hint}
                aria-hidden={hintWaits || undefined}
                className={`pointer-events-auto relative w-64 rounded-2xl bg-white p-3.5 text-sm shadow-float ring-1 ring-black/5 ${
                  hintWaits ? 'invisible' : ''
                }`}
              >
                <p id={hintId} className="leading-relaxed text-slate-700">
                  {voice
                    ? 'Me chame de qualquer tela. Pode escrever ou mandar áudio.'
                    : 'Me chame de qualquer tela. É só escrever o que você precisa.'}
                </p>
                <button
                  type="button"
                  onClick={() => {
                    markHintSeen()
                    // O balão some com o botão tocado: o foco vai para o robô, que ficou no lugar.
                    button.current?.focus()
                  }}
                  className="btn-secondary mt-2.5 min-h-11 px-4 text-sm"
                >
                  Entendi
                </button>
                <span aria-hidden="true" className="absolute -bottom-1.5 right-6 h-3 w-3 rotate-45 bg-white" />
              </div>
            )}
            <button
              ref={button}
              type="button"
              aria-label={label}
              aria-describedby={showHint && !hintWaits ? hintId : undefined}
              aria-expanded={false}
              aria-controls={panelId}
              onClick={() => {
                markHintSeen()
                onOpen()
              }}
              // Um círculo branco (52 px no celular, 56 no computador) com o robô dentro, com folga para a antena e as
              // orelhas não encostarem na borda.
              className="pointer-events-auto flex h-[52px] w-[52px] items-center justify-center rounded-full bg-white shadow-float ring-1 ring-black/5 transition duration-200 ease-mira hover:-translate-y-0.5 active:scale-95 motion-reduce:transition-none motion-reduce:hover:translate-y-0 md:h-14 md:w-14"
            >
              {/* O robô vivo da tela: pisca e, com mouse, acompanha o ponteiro. */}
              <MiraOrb state={state} count={count} size={desktop ? ROBOT_DESKTOP : ROBOT_PHONE} lookKey={pathname} alive />
            </button>
          </motion.div>
        )}
      </AnimatePresence>
      {/* Pronto, não deu: dito uma vez, sem roubar o foco. Só existe nas telas em que o robô flutua. */}
      {here && (
        <p role="status" className="sr-only">
          {visible ? status : ''}
        </p>
      )}
    </>
  )
}
