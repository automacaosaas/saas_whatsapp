import { createRobotController } from '../../../components/robot/robotController'
import type { RobotController } from '../../../components/robot/robotController'
import type { EnhanceContext, Enhancer } from '../../enhance/types'
import { HANDOFF_MAX_CHARS, savePendingPrompt, takePendingPrompt } from '../../handoff'
import {
  CHAT_COPY,
  COUNTER_FROM,
  DONE_BEFORE_NAVIGATE_MS,
  PLACEHOLDERS,
  PLACEHOLDER_INTERVAL_MS,
  SUGGESTIONS,
} from './copy'

/**
 * O realce do chat do site (docs/MIRA_SITE.md, seções 4.11 e 11), sem React. Nenhuma requisição e nenhuma chamada de
 * IA: enviar só guarda o texto neste navegador (`savePendingPrompt`, no `sessionStorage`, nunca na URL) e vai para o
 * cadastro; o app começa a conversa com ele depois do cadastro ou do login.
 *
 * - Enviar: Enter (Shift+Enter quebra a linha), o botão de enviar ou qualquer link `[data-handoff]` da página com texto
 *   na caixa (os de "Entrar" vão para /entrar). Caixa vazia no Enter ou no botão: a região `status` avisa e o foco
 *   volta para a caixa. Se o armazenamento falhar, navega do mesmo jeito.
 * - Sugestões e "Outra ideia" põem o texto inteiro na caixa e focam; nunca enviam.
 * - As dicas da caixa trocam a cada 3,5 s (a partir de 768 px, com movimento, até o primeiro foco).
 * - O robô: foco e digitação → ouvindo (a luz pulsa a cada tecla); olha para a sugestão em foco ou sob o mouse;
 *   enviar → feito, e a página vai (com menos movimento, vai na hora). Quando a seção entra na tela (ou o fio chega,
 *   evento `site:fio-chegou`), a luz da antena chama atenção e ele dá a piscadela: acordou.
 */

export const FIO_EVENT = 'site:fio-chegou'

export interface ChatDeps {
  /** Para onde ir (o navegador, nos testes um espião). */
  navigate?: (href: string) => void
  save?: (text: string) => boolean
  clear?: () => void
  robot?: (svg: SVGSVGElement, ctx: EnhanceContext) => RobotController | null
  wide?: () => boolean
}

const defaults: Required<ChatDeps> = {
  navigate: (href) => window.location.assign(href),
  save: (text) => savePendingPrompt(text),
  clear: () => {
    takePendingPrompt()
  },
  robot: (svg, ctx) => {
    try {
      return createRobotController(svg, { motion: ctx.motion, doneMs: null })
    } catch {
      return null
    }
  },
  wide: () => typeof matchMedia === 'function' && matchMedia('(min-width: 768px)').matches,
}

/** Liga o chat. `deps` só nos testes. */
export function enhanceChat(root: HTMLElement, ctx: EnhanceContext, deps: ChatDeps = {}): () => void {
  const { navigate, save, clear, robot: makeRobot, wide } = { ...defaults, ...deps }
  const form = root.querySelector<HTMLFormElement>('form[data-chat]')
  const box = root.querySelector<HTMLTextAreaElement>('[data-chat-input]')
  if (!form || !box) return () => undefined
  const status = root.querySelector<HTMLElement>('[data-chat-status]')
  const counter = root.querySelector<HTMLElement>('[data-chat-count]')
  const carries = root.querySelector<HTMLElement>('[data-chat-carries]')
  const idea = root.querySelector<HTMLButtonElement>('[data-chat-idea]')
  const suggestions = Array.from(root.querySelectorAll<HTMLButtonElement>('[data-chat-suggestion]'))
  const svg = root.querySelector<SVGSVGElement>('[data-chat-robot] svg')
  const robot = svg ? makeRobot(svg, ctx) : null
  const reduced = ctx.motion === 'reduced'
  const doc = root.ownerDocument
  const cleanups: (() => void)[] = []
  const on = <E extends Event = Event>(target: EventTarget, type: string, handler: (event: E) => void) => {
    const listener = handler as EventListener
    target.addEventListener(type, listener)
    cleanups.push(() => target.removeEventListener(type, listener))
  }

  let focused = false
  let leaving = false
  let nextIdea = 0

  const text = () => box.value.trim()
  const say = (message: string) => {
    if (status) status.textContent = message
  }

  const grow = () => {
    box.style.height = 'auto'
    box.style.height = `${Math.min(box.scrollHeight, 200)}px`
  }

  const refresh = () => {
    const length = Array.from(box.value).length
    if (counter) {
      counter.hidden = length < COUNTER_FROM
      counter.textContent = `${length}/${HANDOFF_MAX_CHARS}`
    }
    if (carries) carries.hidden = text().length === 0
    grow()
  }

  const put = (value: string) => {
    box.value = value
    say('')
    refresh()
    box.focus()
    box.setSelectionRange(box.value.length, box.value.length)
  }

  /** Grava o texto e vai (o botão de enviar e o Enter vão para o cadastro). */
  const go = (href: string) => {
    if (leaving) return
    leaving = true
    save(box.value)
    if (reduced || !robot) {
      navigate(href)
      return
    }
    robot.setState('done')
    setTimeout(() => navigate(href), DONE_BEFORE_NAVIGATE_MS)
  }

  const send = () => {
    if (!text()) {
      say(CHAT_COPY.empty)
      box.focus()
      return
    }
    const target = form.querySelector<HTMLButtonElement>('[data-chat-send]')?.getAttribute('formaction') ?? '/criar-conta'
    go(target)
  }

  on(form, 'submit', (event) => {
    event.preventDefault()
    send()
  })

  on<KeyboardEvent>(box, 'keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault()
      send()
    }
  })

  on(box, 'input', () => {
    say('')
    refresh()
    robot?.pulse()
  })

  on(box, 'focus', () => {
    focused = true
    robot?.setState('listening')
  })

  on(box, 'blur', () => {
    if (!leaving && robot?.state === 'listening') robot.setState('idle')
  })

  if (idea) {
    on(idea, 'click', () => {
      const current = SUGGESTIONS.findIndex((s) => s.text === box.value)
      nextIdea = current >= 0 ? (current + 1) % SUGGESTIONS.length : nextIdea % SUGGESTIONS.length
      put(SUGGESTIONS[nextIdea].text)
      nextIdea += 1
    })
  }

  for (const button of suggestions) {
    on(button, 'click', () => put(button.dataset.chatSuggestion ?? ''))
    on(button, 'focus', () => robot?.lookAtElement(button))
    on(button, 'blur', () => robot?.lookAtElement(null))
    on(button, 'pointerenter', () => robot?.lookAtElement(button))
    on(button, 'pointerleave', () => robot?.lookAtElement(null))
  }

  // Os links da conta, em qualquer lugar da página: com texto na caixa, o texto vai junto; sem texto, nada antigo
  // fica para trás (alguém que escreveu, voltou e apagou).
  on(doc, 'click', (event) => {
    const link = (event.target as Element | null)?.closest?.('a[data-handoff]')
    if (!link) return
    if (text()) save(box.value)
    else clear()
  })

  // As dicas que trocam (a partir de 768 px, com movimento, até o primeiro foco).
  if (!reduced && wide()) {
    let i = 0
    const timer = setInterval(() => {
      if (focused || box.value) {
        clearInterval(timer)
        return
      }
      i = (i + 1) % PLACEHOLDERS.length
      box.placeholder = PLACEHOLDERS[i]
    }, PLACEHOLDER_INTERVAL_MS)
    cleanups.push(() => clearInterval(timer))
  }

  // O robô acorda quando a seção entra na tela (ou quando o fio chega até a antena).
  let woke = false
  const wake = () => {
    if (woke || !robot || reduced) return
    woke = true
    robot.attention()
    robot.wink()
  }
  on(root, FIO_EVENT, wake)
  // A partir de 1024 px, o ramo do fio corre até a antena (enhance/fio.ts) e avisa quando chega: o robô espera por
  // ele (com uma folga, se o fio não vier). Abaixo disso, acorda quando a seção entra.
  const fioFirst = () =>
    Boolean(root.querySelector('[data-fio-branch="chat"]')) && Boolean(doc.defaultView?.matchMedia?.('(min-width: 1024px)').matches)
  if (typeof IntersectionObserver === 'function') {
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting && e.intersectionRatio >= 0.5)) {
          observer.disconnect()
          if (fioFirst()) {
            const timer = setTimeout(wake, 1200)
            cleanups.push(() => clearTimeout(timer))
          } else wake()
        }
      },
      { threshold: [0, 0.5] },
    )
    observer.observe(root)
    cleanups.push(() => observer.disconnect())
  }

  // A página voltou do histórico (botão "voltar"): pode enviar de novo.
  const view = doc.defaultView
  if (view) {
    on(view, 'pageshow', () => {
      leaving = false
      robot?.setState('idle')
    })
  }

  refresh()
  return () => {
    cleanups.forEach((fn) => fn())
    robot?.destroy()
  }
}

const enhance: Enhancer = (root, ctx) => enhanceChat(root, ctx)

export default enhance
