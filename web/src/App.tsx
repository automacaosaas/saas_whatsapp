import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { Logo } from './components/ui'
import { StoreProvider, useStore } from './lib/store'
import { Auth } from './pages/Auth'
import { Automations } from './pages/Automations'
import { Brain } from './pages/Brain'
import { Chat } from './pages/Chat'
import { Connectors } from './pages/Connectors'
import { Conversations } from './pages/Conversations'
import { Home } from './pages/Home'
import { Plans } from './pages/Plans'

function AppRoutes() {
  const { me, booting } = useStore()

  if (booting) {
    return (
      <div className="flex h-full items-center justify-center">
        <span className="animate-pulse">
          <Logo size={32} withName={false} />
        </span>
      </div>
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
        <Route path="conectores" element={<Connectors />} />
        <Route path="cerebro" element={<Brain />} />
        <Route path="automacoes" element={<Automations />} />
        <Route path="planos" element={<Plans />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return (
    <StoreProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </StoreProvider>
  )
}
