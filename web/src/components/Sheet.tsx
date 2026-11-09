import { X } from 'lucide-react'
import { AnimatePresence, motion, useDragControls } from 'motion/react'
import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { EASE } from '../lib/motion'

interface Props {
  open: boolean
  onClose: () => void
  /** Nome da folha para leitores de tela. */
  title: string
  /** Conteúdo do topo, ao lado do botão de fechar (ex.: um título visível). */
  heading?: ReactNode
  /** "alertdialog" para quem pergunta antes de uma ação importante. */
  role?: 'dialog' | 'alertdialog'
  /** Id do texto que explica a folha, lido junto com o título. */
  describedBy?: string
  children: ReactNode
}

const FOCUSABLE = 'a[href], button, input, select, textarea, [tabindex]'

// Com a folha aberta, o resto do app fica inerte: o foco, o toque e o leitor de tela ficam só na folha.
// A folha mora fora do #root (no body), então continua usável. Conta as abertas para a última destravar.
let openSheets = 0

// As folhas abertas, da de baixo para a de cima. Uma folha aberta por cima de outra (uma confirmação sobre a nota, por
// exemplo) é a única que ouve o Esc e o Tab: o Esc fecha só ela, e o Tab não é puxado de volta pela folha de baixo.
const stack: symbol[] = []
const onTop = (sheet: symbol) => stack[stack.length - 1] === sheet

function lockApp() {
  openSheets += 1
  document.getElementById('root')?.setAttribute('inert', '')
}

function unlockApp() {
  openSheets = Math.max(0, openSheets - 1)
  if (openSheets === 0) document.getElementById('root')?.removeAttribute('inert')
}

function focusables(root: HTMLElement): HTMLElement[] {
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
    (el) => el.tabIndex >= 0 && !el.hasAttribute('disabled') && !el.closest('[aria-hidden="true"], [inert]'),
  )
}

/**
 * Folha que sobe de baixo no celular (arraste a alça para fechar) e vira um cartão central no computador.
 * Fecha com Esc ou tocando fora, mantém o Tab dentro dela e devolve o foco para quem abriu.
 */
export function Sheet({ open, onClose, title, heading, role = 'dialog', describedBy, children }: Props) {
  const panel = useRef<HTMLDivElement>(null)
  const drag = useDragControls()
  // Guarda o onClose mais recente sem refazer o efeito: refazer devolveria o foco a cada render.
  const close = useRef(onClose)
  useEffect(() => {
    close.current = onClose
  })

  useEffect(() => {
    if (!open) return
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    // Tab e Shift+Tab dão a volta dentro da folha, sem escapar para a tela de trás.
    const trapTab = (e: KeyboardEvent) => {
      const root = panel.current
      if (!root) return
      const items = focusables(root)
      const first = items[0]
      const last = items[items.length - 1]
      const active = document.activeElement
      const inside = active instanceof Node && root.contains(active)
      if (!first || !last) {
        e.preventDefault()
        root.focus()
      } else if (e.shiftKey && (!inside || active === first || active === root)) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && (!inside || active === last)) {
        e.preventDefault()
        first.focus()
      }
    }
    const me = Symbol('sheet')
    const onKey = (e: KeyboardEvent) => {
      if (!onTop(me)) return
      if (e.key === 'Escape') close.current()
      else if (e.key === 'Tab') trapTab(e)
    }
    stack.push(me)
    lockApp()
    panel.current?.focus()
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      stack.splice(stack.indexOf(me), 1)
      // Primeiro destrava o app: um elemento inerte não recebe foco.
      unlockApp()
      opener?.focus()
    }
  }, [open])

  return createPortal(
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-4">
          <motion.div
            className="absolute inset-0 bg-mira-ink/30 backdrop-blur-[2px]"
            onClick={onClose}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.2 }}
          />
          <motion.div
            ref={panel}
            role={role}
            aria-modal="true"
            aria-label={title}
            aria-describedby={describedBy}
            tabIndex={-1}
            className="relative max-h-[85dvh] w-full overflow-y-auto rounded-t-[28px] bg-white px-4 pb-[calc(env(safe-area-inset-bottom)+1rem)] shadow-float focus:outline-none sm:max-w-md sm:rounded-[28px] sm:pb-5"
            initial={{ y: '100%' }}
            animate={{ y: 0 }}
            exit={{ y: '100%' }}
            transition={{ duration: 0.32, ease: EASE }}
            drag="y"
            dragControls={drag}
            dragListener={false}
            dragConstraints={{ top: 0, bottom: 0 }}
            dragElastic={{ top: 0, bottom: 0.6 }}
            onDragEnd={(_, info) => {
              if (info.offset.y > 80 || info.velocity.y > 500) onClose()
            }}
          >
            <div
              className="flex cursor-grab touch-none justify-center pb-2 pt-3 active:cursor-grabbing"
              onPointerDown={(e) => drag.start(e)}
            >
              <span className="h-1.5 w-10 rounded-full bg-slate-200" />
            </div>
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0 flex-1">{heading}</div>
              <button
                type="button"
                onClick={onClose}
                className="-mr-1 flex h-11 w-11 items-center justify-center rounded-full text-slate-500 transition hover:bg-slate-100 hover:text-mira-ink"
                aria-label="Fechar"
              >
                <X size={18} />
              </button>
            </div>
            {children}
          </motion.div>
        </div>
      )}
    </AnimatePresence>,
    document.body,
  )
}
