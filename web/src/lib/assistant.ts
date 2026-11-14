// A Luvela flutuante: onde a Íris aparece, o que o painel sugere em cada tela e o que vai para o servidor junto da
// mensagem. As regras de tela vêm do plano (docs/MIRA_BRAIN_PLAN.md, seção 3.1).
import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { irisText, noticeCount } from './iris'
import type { MiraContext, Screen } from './screens'
import type { Plan } from './types'

/** Telas que já têm a caixa de mensagem: nelas a Íris não flutua (o painel seria uma segunda caixa). */
const BOX_SCREENS: ReadonlySet<Screen> = new Set<Screen>(['inicio', 'chat'])

/** A Íris flutua nesta tela? Fora das telas do app (um endereço que não é tela), não. */
export function showsLauncher(screen: Screen | null): boolean {
  return screen !== null && !BOX_SCREENS.has(screen)
}

/**
 * Até 3 pedidos prontos por tela, para começar uma conversa no painel. Só o que eu respondo de verdade hoje: em
 * Conversas não entra "quem está esperando resposta", porque as conversas de exemplo moram só no navegador e eu não
 * as vejo. Nenhum pedido aqui anota nada no Cérebro sozinho (um fato errado entraria com um toque).
 */
const screenSuggestions: Partial<Record<Screen, readonly string[]>> = {
  conexoes: ['O que falta eu conectar?', 'O que falta para eu cobrar meus clientes todo dia 5?'],
  cerebro: ['O que você ainda não sabe da empresa?'],
  rotinas: ['Me lembre de pagar o freelancer'],
  conversas: ['Como você responde meus clientes?', 'O que falta para você atender no WhatsApp?'],
  criar: ['Ideias de post para esta semana'],
  privacidade: ['O que você já sabe da minha empresa?'],
}

const MAX_SUGGESTIONS = 3

/** As sugestões do painel para a tela (em Planos, o próximo plano de quem está vendo). */
export function suggestionsFor(screen: Screen | null | undefined, plan: Plan | null | undefined): string[] {
  if (!screen) return []
  if (screen === 'planos') {
    if (plan === 'studio') return ['O que o meu plano inclui?']
    return [`O que muda se eu passar para o ${plan === 'pro' ? 'Studio' : 'Pro'}?`]
  }
  return [...(screenSuggestions[screen] ?? [])].slice(0, MAX_SUGGESTIONS)
}

// Mesmos formatos que o servidor confere (validate_context em app/services/business/screens.py).
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const DIGITS = /^[1-9][0-9]{0,18}$/
const LAYERS: ReadonlySet<string> = new Set(['identity', 'channels', 'customers', 'finance', 'routines'])
const CONNECTORS: ReadonlySet<string> = new Set(['site', 'google_maps', 'whatsapp', 'payments', 'gmail', 'instagram'])
const PLANS: ReadonlySet<string> = new Set(['free', 'pro', 'studio'])

const entityFormats: Record<string, (id: string) => boolean> = {
  thread: (id) => UUID.test(id),
  carousel: (id) => UUID.test(id),
  reminder: (id) => UUID.test(id),
  automation: (id) => DIGITS.test(id),
  fact: (id) => DIGITS.test(id),
  layer: (id) => LAYERS.has(id),
  connector: (id) => CONNECTORS.has(id),
  plan: (id) => PLANS.has(id),
}

/** Só a tela, sem nada aberto nela (toda tela da lista aceita assim). */
export function screenOnly(screen: Screen): MiraContext {
  // O TypeScript não separa a união das telas sozinho; qualquer tela sem coisa aberta é um contexto válido.
  return { screen } as MiraContext
}

/**
 * O contexto que pode ir ao servidor: a coisa aberta só vai com um id no formato certo. Senão vai só a tela, para um
 * id estranho nunca fazer a mensagem do dono voltar com erro (o servidor recusa o contexto inteiro com 422).
 */
export function safeContext(context: MiraContext): MiraContext {
  if (context.entityType === undefined) return screenOnly(context.screen)
  const ok = context.entityId.length <= 64 && (entityFormats[context.entityType]?.(context.entityId) ?? false)
  return ok ? context : screenOnly(context.screen)
}

/** O que a Íris do botão sabe da conversa do painel e dos avisos, para dizer o estado em palavras. */
export interface LauncherStatus {
  /** Avisos abertos (o número da pílula "De olho"). */
  count: number
  /** A resposta da Luvela chegou com o painel fechado e o dono ainda não viu. */
  unread: boolean
  /** A Luvela está respondendo no painel fechado. */
  waiting: boolean
  /** O último envio do painel não saiu. */
  failed: boolean
  /** O modo de trabalho que aparece enquanto ela responde ("Pensando a fundo", "Preparando um exemplo"). */
  mode: string
}

/** O nome do botão do robô: o que ele faz e, depois, o estado ("Falar com a Luvela · 2 avisos"). */
export function launcherLabel(status: LauncherStatus): string {
  const parts = ['Falar com a Luvela']
  if (status.failed) parts.push(irisText('error'))
  else if (status.waiting) parts.push(irisText('thinking', { mode: status.mode }))
  else if (status.unread) parts.push('tenho uma resposta para você')
  if (status.count > 0) parts.push(noticeCount(status.count))
  return parts.join(' · ')
}

/**
 * A moldura do painel da Luvela: no celular, a tela inteira; no computador, 400 px por cima da página (abaixo de
 * 1280 px) ou ao lado dela (a partir de 1280 px). Fica aqui para o painel e o "Abrindo…" dele terem a mesma forma.
 */
export const PANEL_FRAME =
  'fixed inset-0 z-50 flex-col overflow-hidden bg-white focus:outline-none md:inset-y-2 md:left-auto md:right-2 md:z-40 md:w-[400px] md:max-w-[calc(100vw-1rem)] md:rounded-3xl md:shadow-float md:ring-1 md:ring-black/5 xl:static xl:z-auto xl:my-2 xl:mr-2 xl:shrink-0 xl:shadow-soft'

// ---------- o painel aberto, para quem mora fora dele ----------

let panelOpen = false
const panelListeners = new Set<() => void>()

/** O layout avisa quando o painel da Luvela abre ou fecha (o aviso de versão nova sai da frente dele). */
export function setAssistantPanelOpen(open: boolean): void {
  if (panelOpen === open) return
  panelOpen = open
  for (const listener of [...panelListeners]) listener()
}

/** O painel da Luvela está aberto agora. */
export function useAssistantPanelOpen(): boolean {
  return useSyncExternalStore(
    (listener) => {
      panelListeners.add(listener)
      return () => {
        panelListeners.delete(listener)
      }
    },
    () => panelOpen,
    () => false,
  )
}

// ---------- o aparelho: tela, teclado e folhas abertas ----------

/** Uma media query que acompanha mudanças. Sem `matchMedia` (navegador antigo, testes), vale `fallback`. */
export function useMediaQuery(query: string, fallback: boolean): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const list = typeof window.matchMedia === 'function' ? window.matchMedia(query) : null
      list?.addEventListener?.('change', onChange)
      return () => list?.removeEventListener?.('change', onChange)
    },
    [query],
  )
  return useSyncExternalStore(
    subscribe,
    () => (typeof window.matchMedia === 'function' ? window.matchMedia(query).matches : fallback),
    () => fallback,
  )
}

/** Computador ou tablet (≥ 768 px, sem a barra de abas): o painel abre ao lado da página, sem bloquear nada. */
export function useIsDesktop(): boolean {
  return useMediaQuery('(min-width: 768px)', true)
}

/** Onde há mouse dá para pôr o cursor na caixa sozinho; no celular isso abriria o teclado por cima da tela. */
export function hasMouse(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(hover: hover) and (pointer: fine)').matches
}

const NOT_TYPED = new Set(['button', 'checkbox', 'color', 'file', 'hidden', 'image', 'radio', 'range', 'reset', 'submit'])

function opensKeyboard(el: Element | null): boolean {
  if (el instanceof HTMLTextAreaElement) return !el.readOnly
  if (el instanceof HTMLInputElement) return !NOT_TYPED.has(el.type) && !el.readOnly
  return el instanceof HTMLElement && el.isContentEditable
}

/** Diferença de altura que só o teclado explica (barras do navegador mudam bem menos). */
const KEYBOARD_MIN_PX = 150

/**
 * O teclado do celular está aberto? Num aparelho de toque com um campo de texto em foco, ou com a área visível bem
 * menor que a janela (sem zoom). No computador, focar um campo não conta.
 */
export function useKeyboardOpen(): boolean {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const viewport = window.visualViewport
    const touch = typeof window.matchMedia === 'function' ? window.matchMedia('(pointer: coarse)') : null
    const timers = new Set<ReturnType<typeof setTimeout>>()
    const check = () => {
      const typing = Boolean(touch?.matches) && opensKeyboard(document.activeElement)
      const squeezed = viewport
        ? Math.abs(viewport.scale - 1) < 0.01 && window.innerHeight - viewport.height > KEYBOARD_MIN_PX
        : false
      setOpen(typing || squeezed)
    }
    // Ao sair de um campo, o foco só chega ao próximo depois deste evento.
    const later = () => {
      const id = setTimeout(() => {
        timers.delete(id)
        check()
      }, 0)
      timers.add(id)
    }
    check()
    document.addEventListener('focusin', check)
    document.addEventListener('focusout', later)
    viewport?.addEventListener('resize', check)
    return () => {
      document.removeEventListener('focusin', check)
      document.removeEventListener('focusout', later)
      viewport?.removeEventListener('resize', check)
      timers.forEach(clearTimeout)
    }
  }, [])

  return open
}

/**
 * Alguma folha está aberta? A folha (`Sheet`) deixa o app inteiro inerte enquanto está na tela: é esse sinal que a Íris
 * segue para sumir, sem depender de qual tela abriu a folha.
 */
export function useAppInert(): boolean {
  const [inert, setInert] = useState(false)

  useEffect(() => {
    const root = document.getElementById('root')
    if (!root) return
    const update = () => setInert(root.hasAttribute('inert'))
    update()
    const observer = new MutationObserver(update)
    observer.observe(root, { attributes: true, attributeFilter: ['inert'] })
    return () => observer.disconnect()
  }, [])

  return inert
}

/**
 * A área que o celular mostra de verdade (sem o teclado), para o painel em tela cheia caber acima dele. `null`
 * quando não precisa (desligado, ou o navegador não informa).
 */
export function useVisibleArea(enabled: boolean): { top: number; height: number } | null {
  const [area, setArea] = useState<{ top: number; height: number } | null>(null)

  useEffect(() => {
    const viewport = window.visualViewport
    if (!enabled || !viewport) return
    const update = () => setArea({ top: viewport.offsetTop, height: viewport.height })
    update()
    viewport.addEventListener('resize', update)
    viewport.addEventListener('scroll', update)
    return () => {
      viewport.removeEventListener('resize', update)
      viewport.removeEventListener('scroll', update)
    }
  }, [enabled])

  return enabled ? area : null
}

/**
 * Uma marca de "já vi" guardada neste aparelho (o balão de primeira vez). Sem armazenamento local (aba anônima, por
 * exemplo), vale só enquanto o app está aberto.
 */
export function useSeenFlag(key: string): [boolean, () => void] {
  const [seen, setSeen] = useState(() => {
    try {
      return localStorage.getItem(key) === '1'
    } catch {
      return false
    }
  })
  const markSeen = useCallback(() => {
    setSeen(true)
    try {
      localStorage.setItem(key, '1')
    } catch {
      /* sem armazenamento local: vale só nesta visita */
    }
  }, [key])
  return [seen, markSeen]
}
