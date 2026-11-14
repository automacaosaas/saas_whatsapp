import type { EnhanceContext, Enhancer } from '../../enhance/types'
import { HANDOFF_MAX_CHARS, savePendingPrompt, takePendingPrompt } from '../../handoff'
import { CHAT_COPY, COUNTER_FROM } from './copy'

/**
 * A caixa do primeiro pedido (spec v2, 2.9; realce `chat`), sem React, SÓ no build do app (a vitrine não leva este
 * arquivo no pacote: main.ts). Nenhuma requisição e nenhuma chamada de IA: enviar só guarda o texto neste navegador
 * (`savePendingPrompt`, no `sessionStorage`, nunca na URL) e vai para o cadastro; o app começa a conversa com ele
 * depois do cadastro ou do login. Este é o único arquivo do site que importa `handoff.ts`.
 *
 * - Enviar: Enter (Shift+Enter quebra a linha), o botão de enviar ou qualquer link `[data-handoff]` da página com texto
 *   na caixa (os de "Entrar" vão para /entrar). Caixa vazia no Enter ou no botão: a região `status` avisa e o foco
 *   volta para a caixa. Se o armazenamento falhar, navega do mesmo jeito.
 * - As sugestões põem o texto inteiro na caixa e focam; nunca enviam.
 * - "Seu texto vai junto." aparece só com texto na caixa, por `visibility` (o espaço dela já está reservado).
 * - Nada troca sozinho: a dica da caixa é uma só. O rosto no cartão é do realce `face` (faceClient.ts).
 */
export interface ChatDeps {
  /** Para onde ir (o navegador; nos testes, um espião). */
  navigate?: (href: string) => void
  save?: (text: string) => boolean
  clear?: () => void
}

const defaults: Required<ChatDeps> = {
  navigate: (href) => window.location.assign(href),
  save: (text) => savePendingPrompt(text),
  clear: () => {
    takePendingPrompt()
  },
}

/** Liga a caixa. `deps` só nos testes. */
export function enhanceChat(root: HTMLElement, _ctx: EnhanceContext, deps: ChatDeps = {}): () => void {
  const { navigate, save, clear } = { ...defaults, ...deps }
  const form = root.querySelector<HTMLFormElement>('form[data-chat]')
  const box = root.querySelector<HTMLTextAreaElement>('[data-chat-input]')
  if (!form || !box) return () => undefined
  const status = root.querySelector<HTMLElement>('[data-chat-status]')
  const counter = root.querySelector<HTMLElement>('[data-chat-count]')
  const carries = root.querySelector<HTMLElement>('[data-chat-carries]')
  const suggestions = Array.from(root.querySelectorAll<HTMLButtonElement>('[data-chat-suggestion]'))
  const doc = root.ownerDocument
  const cleanups: (() => void)[] = []
  const on = <E extends Event = Event>(target: EventTarget, type: string, handler: (event: E) => void) => {
    const listener = handler as EventListener
    target.addEventListener(type, listener)
    cleanups.push(() => target.removeEventListener(type, listener))
  }

  let leaving = false

  const text = () => box.value.trim()
  const say = (message: string) => {
    if (status) status.textContent = message
  }

  const grow = () => {
    box.style.height = 'auto'
    if (box.scrollHeight > 0) box.style.height = `${Math.min(box.scrollHeight, 200)}px`
  }

  const refresh = () => {
    const length = Array.from(box.value).length
    if (counter) {
      counter.hidden = length < COUNTER_FROM
      counter.textContent = `${length}/${HANDOFF_MAX_CHARS}`
    }
    if (carries) carries.style.visibility = text().length ? 'visible' : ''
    grow()
  }

  const put = (value: string) => {
    box.value = value
    say('')
    refresh()
    box.focus()
    box.setSelectionRange(box.value.length, box.value.length)
  }

  /** Grava o texto e vai. */
  const go = (href: string) => {
    if (leaving) return
    leaving = true
    save(box.value)
    navigate(href)
  }

  const send = () => {
    if (!text()) {
      say(CHAT_COPY.empty)
      box.focus()
      return
    }
    // O destino vem do HTML do servidor (o botão de enviar): o cliente não conhece os endereços da conta.
    const target = form.querySelector<HTMLButtonElement>('[data-chat-send]')?.getAttribute('formaction')
    if (target) go(target)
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
  })

  for (const button of suggestions) on(button, 'click', () => put(button.dataset.chatSuggestion ?? ''))

  // Os links da conta, em qualquer lugar da página: com texto na caixa, o texto vai junto; sem texto, nada antigo
  // fica para trás (alguém que escreveu, voltou e apagou).
  on(doc, 'click', (event) => {
    const link = (event.target as Element | null)?.closest?.('a[data-handoff]')
    if (!link) return
    if (text()) save(box.value)
    else clear()
  })

  // A página voltou do histórico (botão "voltar"): pode enviar de novo.
  const view = doc.defaultView
  if (view) on(view, 'pageshow', () => (leaving = false))

  refresh()
  return () => {
    cleanups.forEach((fn) => fn())
  }
}

const enhance: Enhancer = (root, ctx) => enhanceChat(root, ctx)

export default enhance
