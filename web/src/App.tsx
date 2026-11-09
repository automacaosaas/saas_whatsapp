import { WifiOff } from 'lucide-react'
import { MotionConfig, motion, useReducedMotion } from 'motion/react'
import { lazy } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { Logo } from './components/Logo'
import { UpdateBanner } from './components/UpdateBanner'
import { transition } from './lib/motion'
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
        {/* Para quem pede menos movimento, o logo fica parado (o pulso é infinito). */}
        <motion.span
          animate={reduceMotion ? undefined : { scale: [1, 1.08, 1], opacity: [0.7, 1, 0.7] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
        >
          <Logo size={40} withName={false} />
        </motion.span>
        <span role="status" className="sr-only">
          Abrindo a Mira…
        </span>
      </main>
    )
  }

  // Sem internet ou com o servidor fora, a pessoa continua com a conta dela: não é hora de mostrar o cadastro.
  if (bootError) {
    const offline = bootError.status === 0
    return (
      <main className="flex h-full flex-col items-center justify-center gap-3 px-6 text-center">
        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-mira-blue/10 text-mira-blue" aria-hidden="true">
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
        <Route path="*" element={<Auth />} />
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
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user" transition={transition}>
      <StoreProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <AppRoutes />
        </BrowserRouter>
        <UpdateBanner />
      </StoreProvider>
    </MotionConfig>
  )
}
