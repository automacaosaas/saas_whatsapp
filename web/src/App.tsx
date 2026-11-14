import { WifiOff } from 'lucide-react'
import { MotionConfig, motion, useReducedMotion } from 'motion/react'
import { lazy, useEffect, useRef } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { Logo } from './components/Logo'
import { UpdateBanner } from './components/UpdateBanner'
import { transition } from './lib/motion'
import { authModeForPath, goToSite, pathForAuthMode, signedInTarget } from './lib/siteHandoff'
import type { SignedInTarget } from './lib/siteHandoff'
import { StoreProvider, useStore } from './lib/store'
import { Auth } from './pages/Auth'
import { Home } from './pages/Home'

// A tela inicial e a de entrar vêm junto com o app; as outras chegam quando alguém abre (o primeiro carregamento fica leve).
const pages = {
  rotinas: () => import('./pages/Automations'),
  cerebro: () => import('./pages/Brain'),
  chat: () => import('./pages/Chat'),
  conexoes: () => import('./pages/Connectors'),
  conversas: () => import('./pages/Conversations'),
  criar: () => import('./pages/Create'),
  planos: () => import('./pages/Plans'),
  privacidade: () => import('./pages/Privacy'),
}
const Automations = lazy(() => pages.rotinas().then((m) => ({ default: m.Automations })))
const Brain = lazy(() => pages.cerebro().then((m) => ({ default: m.Brain })))
const Chat = lazy(() => pages.chat().then((m) => ({ default: m.Chat })))
const Connectors = lazy(() => pages.conexoes().then((m) => ({ default: m.Connectors })))
const Conversations = lazy(() => pages.conversas().then((m) => ({ default: m.Conversations })))
const Create = lazy(() => pages.criar().then((m) => ({ default: m.Create })))
const Plans = lazy(() => pages.planos().then((m) => ({ default: m.Plans })))
const Privacy = lazy(() => pages.privacidade().then((m) => ({ default: m.Privacy })))

// O app abriu direto numa dessas telas (um link, um recarregar): a parte dela já vem junto com a conta, em vez de só
// depois que a conta abrir.
if (typeof window !== 'undefined') {
  const first = window.location.pathname.split('/')[1]?.toLowerCase() as keyof typeof pages | undefined
  if (first && Object.hasOwn(pages, first)) void pages[first]().catch(() => undefined)
}

export function AppRoutes() {
  const { me, booting, bootError, retryBoot } = useStore()
  const reduceMotion = useReducedMotion()

  if (booting) {
    return (
      <main className="flex h-full items-center justify-center">
        {/* A abertura do app: o símbolo em cores, com a luz acesa. Para quem pede menos movimento, ele fica parado (o
            pulso é infinito). */}
        <motion.span
          animate={reduceMotion ? undefined : { scale: [1, 1.08, 1], opacity: [0.7, 1, 0.7] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
        >
          <Logo kind="symbol" size={40} tone="color" label={null} />
        </motion.span>
        <span role="status" className="sr-only">
          Abrindo a Luvela…
        </span>
      </main>
    )
  }

  // Sem internet ou com o servidor fora, a pessoa continua com a conta dela: não é hora de mostrar o cadastro.
  if (bootError) {
    const offline = bootError.status === 0
    return (
      <main className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-mira-ink/[.06] text-mira-ink" aria-hidden="true">
          <WifiOff size={26} />
        </span>
        <h1 className="text-xl font-bold tracking-tight">{offline ? 'Sem conexão agora' : 'Não consegui abrir agora'}</h1>
        <p className="max-w-sm text-[15px] text-mira-muted">
          {offline
            ? 'Não consegui falar com o servidor. Confira sua internet e tente de novo.'
            : 'Não consegui falar com o servidor agora. Tente de novo em instantes.'}
        </p>
        <button type="button" onClick={retryBoot} className="btn-primary mt-2 min-h-12 px-6 text-[15px]">
          Tentar de novo
        </button>
      </main>
    )
  }

  if (!me) {
    return (
      <Routes>
        <Route path="*" element={<SignedOut />} />
      </Routes>
    )
  }

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<Home />} />
        <Route path="chat/:id" element={<Chat />} />
        <Route path="conversas" element={<Conversations />} />
        <Route path="criar" element={<Create />} />
        <Route path="rotinas" element={<Automations />} />
        <Route path="cerebro" element={<Brain />} />
        <Route path="conexoes" element={<Connectors />} />
        <Route path="planos" element={<Plans />} />
        <Route path="privacidade" element={<Privacy />} />
        {/* Endereços antigos continuam funcionando. */}
        <Route path="conectores" element={<Navigate to="/conexoes" replace />} />
        <Route path="automacoes" element={<Navigate to="/rotinas" replace />} />
        {/* O resto vai para o Início. Os botões do site levam para /entrar e /criar-conta e o app instalado abre em
            /inicio: com a sessão aberta, esses três vão para o Início ou para a conversa nova com o pedido escrito no
            site. */}
        <Route path="*" element={<SignedInLanding />} />
      </Route>
    </Routes>
  )
}

/**
 * Sem sessão, toda rota mostra a tela de entrar. /criar-conta abre em "Criar conta", /entrar e /inicio em "Entrar";
 * trocar de aba nessas duas troca o endereço junto (recarregar mantém a aba). Nas outras rotas o endereço fica: depois
 * de entrar, a pessoa cai onde queria ir.
 */
function SignedOut() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const routeMode = authModeForPath(pathname)
  return (
    <Auth
      initialMode={routeMode}
      onModeChange={routeMode ? (mode) => navigate(pathForAuthMode(mode), { replace: true }) : undefined}
    />
  )
}

/**
 * Com a sessão, um endereço que não é tela do app. Em /entrar, /criar-conta ou /inicio (logo depois do cadastro ou do
 * login, ou o app instalado abrindo): o Início ou, se a pessoa escreveu um pedido no site, a conversa nova com ele. Nos
 * outros (endereço velho ou errado): o Início, sem mexer no pedido.
 *
 * Decide uma vez só, com o endereço de quando abriu: o StrictMode roda o efeito duas vezes em desenvolvimento, e na
 * troca de tela a tela que sai fica alguns instantes animando e já vê o endereço novo (ela não pode decidir de novo).
 */
function SignedInLanding() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const arrivedAt = useRef(pathname)
  const decided = useRef<SignedInTarget | null>(null)
  useEffect(() => {
    if (decided.current) return
    decided.current = authModeForPath(arrivedAt.current) ? signedInTarget() : { to: '/' }
    navigate(decided.current.to, { replace: true, state: decided.current.state })
  }, [navigate])
  return null
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user" transition={transition}>
      <StoreProvider onLeave={goToSite}>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AppRoutes />
        </BrowserRouter>
        <UpdateBanner />
      </StoreProvider>
    </MotionConfig>
  )
}
