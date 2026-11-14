import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { Component, Suspense, lazy, useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { useLocation, useNavigate, useOutlet } from 'react-router-dom'
import { chatLabel } from '../lib/ai'
import { PANEL_FRAME, launcherLabel, setAssistantPanelOpen, showsLauncher, useIsDesktop, useMediaQuery } from '../lib/assistant'
import { onOpenMira } from '../lib/events'
import { useNoticeCount } from '../lib/firstSteps'
import { NOTICES_FOCUS } from '../lib/home'
import type { HomeState } from '../lib/home'
import { IRIS_DONE_MS, irisText } from '../lib/iris'
import type { IrisState } from '../lib/iris'
import { EASE } from '../lib/motion'
import { screenFromPath, screenNames } from '../lib/screens'
import type { MiraContext, Screen } from '../lib/screens'
import { useStore } from '../lib/store'
import { useMiraContext } from '../lib/useMiraScreen'
import { AgentStatus } from './AgentStatus'
import { AssistantLauncher } from './AssistantLauncher'
import { BottomNav } from './BottomNav'
import type { ThreadActivity } from './ChatThread'
import { DocumentSheet } from './DocumentSheet'
import { Logo } from './Logo'
import { MiraOrb } from './MiraOrb'
import { NoticeFeed } from './NoticeFeed'
import { Sheet } from './Sheet'
import { Sidebar } from './Sidebar'
import { Alert } from './ui'

// O painel (com a conversa inteira) chega sob demanda, como a tela do Chat: o primeiro carregamento do app fica leve.
const loadPanel = () => import('./AssistantPanel')
const AssistantPanel = lazy(() => loadPanel().then((m) => ({ default: m.AssistantPanel })))
/** Depois que o app abre, o painel já é buscado com calma: o primeiro toque no robô abre na hora. */
const PRELOAD_PANEL_MS = 1500

interface AssistantState {
  open: boolean
  /** Já abriu alguma vez: o painel monta na primeira e fica montado (a conversa continua entre uma vez e outra). */
  mounted: boolean
  /** Muda a cada abertura (a etiqueta da tela volta, e o foco entra de novo). */
  openId: number
  /** O contexto pedido por quem abriu (`openMira`); vale até o dono trocar de tela. */
  asked: MiraContext | null
}

const NO_ACTIVITY: ThreadActivity = { waitingSince: null, failed: false, reply: null }

// A lista de avisos dentro da folha: sem o cartão em volta (a folha já é o cartão).
const NOTICES_IN_SHEET = '!max-w-none !rounded-none !bg-transparent !p-0 !shadow-none !ring-0 !backdrop-blur-none sm:!p-0'

/** O título da aba fora das telas do app (o mesmo do index.html). */
const APP_TITLE = 'Luvela · a IA que aprende a sua empresa'
/** Quanto tempo a troca de tela espera a tela nova chegar (a saída animada da velha e a parte dela, se vier sob demanda). */
const NEW_PAGE_WAIT_MS = 4000

export function AppLayout() {
  const { me, meter, watch, conversations } = useStore()
  const location = useLocation()
  const { pathname, search } = location
  const navigate = useNavigate()
  const desktop = useIsDesktop()
  // A partir de 1280 px a conversa com um cliente fica no meio da coluna, longe do canto do robô.
  const wide = useMediaQuery('(min-width: 1280px)', true)
  const screen = screenFromPath(pathname)
  const here = useMiraContext()
  const panelId = useId()
  const launcher = useRef<HTMLButtonElement>(null)
  const opener = useRef<HTMLElement | null>(null)
  const [assistant, setAssistant] = useState<AssistantState>({ open: false, mounted: false, openId: 0, asked: null })
  const [noticesOpen, setNoticesOpen] = useState(false)
  const [activity, setActivity] = useState<ThreadActivity>(NO_ACTIVITY)
  const [unread, setUnread] = useState(false)
  // Duas marcas para a resposta que chega com o painel fechado. `arrived`: toda resposta, por um instante (o "Pronto:
  // respondi sua mensagem." dito ao leitor de tela). `done`: o desenho do "feito" no robô, só quando a resposta
  // concluiu uma tarefa (anotou, corrigiu ou marcou um lembrete); pedir um ok, falhar ou mexer com dinheiro, imposto ou
  // notas nunca mostra o "feito".
  const [arrived, setArrived] = useState(false)
  const [done, setDone] = useState(false)
  const [focusBack, setFocusBack] = useState(0)

  const openAssistant = useCallback((asked: MiraContext | null) => {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setUnread(false)
    setArrived(false)
    setDone(false)
    setAssistant((a) => ({ open: true, mounted: true, openId: a.openId + 1, asked }))
  }, [])

  const closeAssistant = useCallback(() => {
    setAssistant((a) => ({ ...a, open: false }))
    setFocusBack((n) => n + 1)
  }, [])

  // Qualquer tela pode chamar a Luvela (`openMira`), com o contexto do que está aberto nela. Escuta antes de a tela
  // aparecer: um toque logo na abertura já encontra quem atenda.
  useLayoutEffect(() => onOpenMira((context) => openAssistant(context ?? null)), [openAssistant])

  useEffect(() => {
    const id = setTimeout(() => void loadPanel().catch(() => undefined), PRELOAD_PANEL_MS)
    return () => clearTimeout(id)
  }, [])

  // Quem mora fora do layout (o aviso de versão nova) sabe se o painel está aberto, para não ficar por cima dele.
  useEffect(() => {
    setAssistantPanelOpen(assistant.open)
    return () => setAssistantPanelOpen(false)
  }, [assistant.open])

  // Fechou pelo × ou pelo Esc: o foco volta para quem abriu ou, se ele sumiu, para o robô.
  useEffect(() => {
    if (!focusBack) return
    const back = opener.current
    const usable = back && back !== document.body && back.isConnected && !back.closest('[hidden], [inert]')
    ;(usable ? back : launcher.current)?.focus()
  }, [focusBack])

  // Um aviso levou a outro lugar (ou à mesma tela): a folha de avisos fecha.
  useEffect(() => {
    setNoticesOpen(false)
  }, [location.key])

  // Trocou de tela. No celular, o painel cobre a tela inteira e fecha junto; no computador, ele continua ao lado da
  // página, menos no Início e no Chat, que já têm a caixa.
  const lastPath = useRef(pathname)
  useEffect(() => {
    if (lastPath.current === pathname) return
    lastPath.current = pathname
    const keep = desktop && showsLauncher(screenFromPath(pathname))
    setAssistant((a) => ({ ...a, asked: null, open: a.open && keep }))
  }, [pathname, desktop])

  // A resposta chegou com o painel fechado: o robô fica com o ponto até o dono abrir, e o "Pronto" é dito uma vez. O
  // "feito" (as pálpebras e a luz verde por um instante) só vem quando a resposta concluiu uma tarefa.
  const wasWaiting = useRef(false)
  useEffect(() => {
    const waitingNow = activity.waitingSince !== null
    const finished = wasWaiting.current && !waitingNow && !activity.failed
    wasWaiting.current = waitingNow
    if (finished && !assistant.open) {
      setUnread(true)
      setArrived(true)
      if (activity.reply === 'task') setDone(true)
    }
  }, [activity, assistant.open])

  useEffect(() => {
    if (!arrived) return
    const id = setTimeout(() => setArrived(false), IRIS_DONE_MS)
    return () => clearTimeout(id)
  }, [arrived])

  useEffect(() => {
    if (!done) return
    const id = setTimeout(() => setDone(false), IRIS_DONE_MS)
    return () => clearTimeout(id)
  }, [done])

  // O número da pílula e do robô segue a lista de avisos (sem os de primeiro uso enquanto o cartão do Início aparece).
  const noticeCount = useNoticeCount(watch?.notices)
  const count = noticeCount ?? 0
  const waiting = activity.waitingSince !== null
  const irisState: IrisState = activity.failed
    ? 'error'
    : waiting
      ? 'thinking'
      : done
        ? 'done'
        : count > 0 || unread
          ? 'attention'
          : 'idle'
  const mode = me?.agentMode === 'ai' ? chatLabel(me, meter) : 'Preparando um exemplo'
  const label = launcherLabel({ count, unread, waiting, failed: activity.failed, mode })
  const status = activity.failed ? irisText('error') : arrived ? irisText('done', { result: 'respondi sua mensagem.' }) : ''

  // No celular, a conversa com um cliente ocupa a tela toda: sem a barra do app em cima (ela já tem o seu cabeçalho).
  // Até 1280 px, o robô também sai, para não ficar por cima da caixa de mensagem da conversa.
  const openConversation = pathname === '/conversas' ? new URLSearchParams(search).get('c') : null
  const conversationOpen = openConversation !== null && conversations.some((c) => c.id === openConversation)

  // "De olho" abre os avisos: no Início, rola até eles; nas outras telas, abre a folha com a lista.
  const openNotices = () => {
    if (screen === 'inicio') navigate('/', { replace: true, state: { focus: NOTICES_FOCUS } satisfies HomeState })
    else setNoticesOpen(true)
  }

  // No celular, o painel é a tela inteira: o resto do app fica parado atrás (nem foco, nem toque, nem leitor de tela).
  const modal = assistant.open && !desktop
  const screenSaid = useScreenChange(screen)

  return (
    <div className="flex h-full bg-mira-bg">
      {/* Com nome: em Conversas, a lista das conversas também é uma área à parte, e as duas não se confundem. */}
      <aside inert={modal} aria-label="Menu" className="hidden w-64 shrink-0 md:block">
        <Sidebar />
      </aside>

      {/* No celular, o espaço de baixo é da barra de abas (e da área segura do aparelho). */}
      <main
        inert={modal}
        className={`flex min-w-0 flex-1 flex-col pb-[calc(var(--tabbar-h)+env(safe-area-inset-bottom))] md:py-2 md:pr-2 ${
          conversationOpen ? 'pt-[env(safe-area-inset-top)]' : ''
        }`}
      >
        {!conversationOpen && (
          <header className="flex items-center justify-between gap-3 px-4 pb-2.5 pt-[max(0.75rem,env(safe-area-inset-top))] md:hidden">
            {/* A assinatura de 20 px; abaixo de 360 px, só o símbolo (a assinatura e o "De olho" não cabem juntos). Um dos
                dois aparece em qualquer largura. */}
            <Logo size={20} className="hidden min-[360px]:block" />
            <Logo kind="symbol" size={24} className="min-[360px]:hidden" />
            <AgentStatus count={noticeCount} lastCheck={watch?.checkedAt} onOpen={openNotices} />
          </header>
        )}
        <WorkspaceWarning />
        <div className="relative min-h-0 flex-1 overflow-hidden bg-white md:rounded-3xl md:shadow-soft md:ring-1 md:ring-black/5">
          <PageTransition />
          <AssistantLauncher
            me={me}
            panelOpen={assistant.open}
            hidden={noticesOpen || (conversationOpen && !wide)}
            state={irisState}
            count={count}
            label={label}
            status={status}
            panelId={panelId}
            onOpen={() => openAssistant(null)}
            buttonRef={launcher}
          />
        </div>
      </main>

      {assistant.mounted && (
        <PanelErrorBoundary open={assistant.open} onClose={closeAssistant}>
          <Suspense fallback={assistant.open ? <PanelLoading /> : null}>
            <AssistantPanel
              id={panelId}
              open={assistant.open}
              openId={assistant.openId}
              context={assistant.asked ?? here}
              onClose={closeAssistant}
              onActivity={setActivity}
              onOpenNotices={() => setNoticesOpen(true)}
            />
          </Suspense>
        </PanelErrorBoundary>
      )}

      <div inert={modal}>
        <BottomNav />
      </div>

      {/* Aberta de outra tela, a folha mostra também o resumo da Luvela (no Início ele fica sob a saudação). */}
      <Sheet open={noticesOpen} onClose={() => setNoticesOpen(false)} title="Avisos">
        <NoticeFeed className={NOTICES_IN_SHEET} showBrief />
      </Sheet>

      {/* As notas fiscais (F1.7): o "+" da caixa e o Cérebro chamam `openDocumentUpload()`, de qualquer tela. */}
      <DocumentSheet />

      {/* A tela nova, dita uma vez para o leitor de tela quando o foco ficou no menu (ou na barra de abas). */}
      <p aria-live="polite" aria-atomic="true" data-testid="screen-said" className="sr-only">
        {screenSaid.text}
        {screenSaid.n % 2 === 1 ? '\u00a0' : ''}
      </p>
    </div>
  )
}

/**
 * Trocou de tela: o título da aba diz qual é ("Rotinas · Luvela", para o histórico e para o leitor de tela). Se o foco se
 * perdeu (o link tocado saiu junto com a tela velha), ele vai para o título da tela nova; se ficou num lugar que continua
 * na tela (o menu, a barra de abas, o painel da Luvela), fica lá, e o nome da tela nova é dito numa região de status.
 * Na abertura do app nada se mexe.
 */
function useScreenChange(screen: Screen | null) {
  const { pathname } = useLocation()
  const section = pathname.split('/')[1] || 'inicio'
  const [said, setSaid] = useState({ text: '', n: 0 })
  const first = useRef(true)

  useEffect(() => {
    document.title = screen ? `${screenNames[screen]} · Luvela` : APP_TITLE
  }, [screen])
  useEffect(() => () => void (document.title = APP_TITLE), [])

  useEffect(() => {
    if (first.current) {
      first.current = false
      return
    }
    const name = screen ? screenNames[screen] : ''
    const until = Date.now() + NEW_PAGE_WAIT_MS
    let frame = 0
    const lost = () => {
      const active = document.activeElement
      return !active || active === document.body || !active.isConnected || Boolean(active.closest('[hidden], [inert]'))
    }
    const look = () => {
      const heading = document.querySelector<HTMLElement>(`[data-page="${section}"] h1`)
      if (!heading) {
        if (Date.now() < until) frame = requestAnimationFrame(look)
        return
      }
      if (lost()) {
        if (!heading.hasAttribute('tabindex')) heading.tabIndex = -1
        heading.focus({ preventScroll: true })
      } else if (name) {
        setSaid((s) => ({ text: name, n: s.n + 1 }))
      }
    }
    frame = requestAnimationFrame(look)
    return () => cancelAnimationFrame(frame)
    // Só a troca de endereço conta (a tela e a seção vêm dele).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pathname])

  return said
}

/** O painel ainda chegando (só na primeira vez, e só se ele não veio antes): a mesma moldura, com o robô. */
function PanelLoading() {
  return (
    <div className={`flex ${PANEL_FRAME} items-center justify-center gap-3`}>
      <MiraOrb size={28} />
      <p role="status" className="text-sm text-mira-muted">
        Abrindo…
      </p>
    </div>
  )
}

/**
 * Se a parte do painel não chegar (sem internet, ou uma versão nova da Luvela entrou no ar), o painel diz o que houve e
 * oferece atualizar, sem derrubar a tela que está aberta atrás dele.
 */
class PanelErrorBoundary extends Component<{ open: boolean; onClose: () => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    if (!this.props.open) return null
    return (
      <div role="alert" className={`flex ${PANEL_FRAME} items-center justify-center gap-3 px-6 text-center`}>
        <p className="font-semibold">Não consegui abrir a Luvela aqui agora.</p>
        <p className="max-w-xs text-sm text-mira-muted">
          Confira sua internet. Se ela estiver boa, pode ser uma versão nova da Luvela chegando: é só atualizar.
        </p>
        <div className="flex gap-2">
          <button type="button" onClick={() => window.location.reload()} className="btn-primary min-h-11 px-5 text-sm">
            Atualizar
          </button>
          <button type="button" onClick={this.props.onClose} className="btn-secondary min-h-11 px-5 text-sm">
            Fechar
          </button>
        </div>
      </div>
    )
  }
}

/** Parte da empresa não carregou ao entrar: em vez de telas vazias sem explicação, um aviso com "Tentar de novo". */
function WorkspaceWarning() {
  const { workspaceFailed, reloadWorkspace } = useStore()
  const [retrying, setRetrying] = useState(false)
  if (!workspaceFailed) return null

  const retry = async () => {
    setRetrying(true)
    await reloadWorkspace()
    setRetrying(false)
  }

  return (
    <div className="px-4 pb-2 md:px-0">
      <Alert className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2">
        <span>Não consegui carregar tudo agora, então algumas telas podem aparecer vazias.</span>
        <button type="button" onClick={() => void retry()} disabled={retrying} className="min-h-11 font-semibold underline">
          {retrying ? 'Tentando…' : 'Tentar de novo'}
        </button>
      </Alert>
    </div>
  )
}

/**
 * Troca de tela com fade + 6 px. A chave é a seção ("/chat/novo" → "/chat/123" não pisca).
 * As telas chegam sob demanda: enquanto a parte dela carrega, o espaço fica parado (sem pulo nem piscada).
 */
function PageTransition() {
  const { pathname } = useLocation()
  const outlet = useOutlet()
  const section = pathname.split('/')[1] || 'inicio'

  // A primeira tela depois de abrir o app já pinta pronta (sem o fade): o texto dela aparece assim que chega.
  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={section}
        data-page={section}
        className="h-full"
        initial={{ opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0, transition: { duration: 0.28, ease: EASE } }}
        exit={{ opacity: 0, transition: { duration: 0.15, ease: EASE } }}
      >
        <PageErrorBoundary>
          <Suspense fallback={<PageLoading />}>{outlet}</Suspense>
        </PageErrorBoundary>
      </motion.div>
    </AnimatePresence>
  )
}

/** O normal é a tela abrir na hora: nada aparece no primeiro instante, e só uma demora de verdade mostra o sinal. */
function PageLoading() {
  const [slow, setSlow] = useState(false)
  // Para quem pede menos movimento, o logo fica parado (o pulso da opacidade é infinito).
  const reduceMotion = useReducedMotion()

  useEffect(() => {
    const id = setTimeout(() => setSlow(true), 400)
    return () => clearTimeout(id)
  }, [])

  return (
    <div className="flex h-full items-center justify-center">
      {slow && (
        <motion.span
          role="status"
          initial={{ opacity: 0 }}
          animate={reduceMotion ? { opacity: 1 } : { opacity: [0.5, 1, 0.5] }}
          transition={reduceMotion ? { duration: 0 } : { duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
        >
          <Logo kind="symbol" size={32} label={null} />
          <span className="sr-only">Abrindo a tela…</span>
        </motion.span>
      )}
    </div>
  )
}

/**
 * Se a parte de uma tela não chegar (sem internet, ou uma versão nova da Luvela acabou de entrar no ar), mostra o que
 * houve e um botão para atualizar, em vez de deixar o app em branco.
 */
class PageErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
        <p role="alert" className="font-semibold">
          Não consegui abrir esta tela.
        </p>
        <p className="max-w-xs text-sm text-mira-muted">
          Confira sua internet. Se ela estiver boa, pode ser uma versão nova da Luvela chegando: é só atualizar.
        </p>
        <button type="button" onClick={() => window.location.reload()} className="btn-primary min-h-11 px-5 text-sm">
          Atualizar
        </button>
      </div>
    )
  }
}
