import { m } from 'motion/react'
import type { ReactNode } from 'react'
import { EASE } from '../../lib/motion'

/**
 * Uma parte da cena que entra (docs/MIRA_SITE.md, seção 9.2): o que ainda não apareceu fica `hidden` e vazio (o leitor
 * de tela não encontra, e o HTML do servidor não carrega o que só existe no meio da cena, como o "pensando"); ao
 * aparecer, opacidade + y 8 → 0 em 250 ms, a curva do app. Sem animação na primeira pintura (`initial={false}`): o
 * HTML do servidor e a hidratação já mostram o estado certo.
 */
const shown = { opacity: 1, y: 0 }
const waiting = { opacity: 0, y: 8 }
const transition = { duration: 0.25, ease: EASE }

export function AppearItem({ show, className, children }: { show: boolean; className?: string; children: ReactNode }) {
  return (
    <m.li hidden={!show} className={className} initial={false} animate={show ? shown : waiting} transition={transition}>
      {show ? children : null}
    </m.li>
  )
}

export function AppearBlock({ show, className, children }: { show: boolean; className?: string; children: ReactNode }) {
  return (
    <m.div hidden={!show} className={className} initial={false} animate={show ? shown : waiting} transition={transition}>
      {show ? children : null}
    </m.div>
  )
}
