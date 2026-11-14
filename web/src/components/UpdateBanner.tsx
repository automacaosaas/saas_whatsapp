import { RefreshCw, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useState } from 'react'
import { useAssistantPanelOpen, useIsDesktop } from '../lib/assistant'
import { EASE } from '../lib/motion'
import { useUpdateReady } from '../lib/update'

/**
 * Chegou uma versão nova da Luvela: um aviso pequeno, e a pessoa escolhe a hora de atualizar. No computador ele fica
 * embaixo, à esquerda do robô (nunca em cima dele), e sai da frente enquanto o painel da Luvela está aberto: o painel
 * ocupa o canto, e a caixa de mensagem dele não pode ficar tapada. Fechado o painel, o aviso volta.
 */
export function UpdateBanner() {
  const ready = useUpdateReady()
  const [hidden, setHidden] = useState(false)
  const panelOpen = useAssistantPanelOpen()
  const desktop = useIsDesktop()

  return (
    <AnimatePresence>
      {ready && !hidden && !(panelOpen && desktop) && (
        <motion.div
          role="status"
          // `on-dark`: no fundo noite, o anel de foco fica no azul claro do escuro (o azul-texto quase some ali).
          className="on-dark fixed inset-x-4 bottom-[calc(var(--tabbar-h)+env(safe-area-inset-bottom)+0.75rem)] z-40 mx-auto flex max-w-md items-center gap-2 rounded-2xl bg-mira-ink py-1.5 pl-4 pr-1.5 text-sm text-white shadow-float md:bottom-6 md:left-auto md:right-24 md:mx-0 md:max-w-[min(28rem,calc(100vw-24rem))]"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 12 }}
          transition={{ duration: 0.3, ease: EASE }}
        >
          <span className="min-w-0 flex-1">Chegou uma versão nova da Luvela.</span>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full bg-white px-4 font-semibold text-mira-ink transition-colors hover:bg-luvela-luar"
          >
            <RefreshCw size={15} aria-hidden="true" /> Atualizar
          </button>
          <button
            type="button"
            onClick={() => setHidden(true)}
            aria-label="Fechar aviso de versão nova"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-white/80 transition-colors hover:bg-white/10 hover:text-white"
          >
            <X size={17} />
          </button>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
