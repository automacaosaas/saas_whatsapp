// De onde o dono chama a Luvela: cada tela diz quem ela é (e, se houver, a coisa aberta nela, como a conexão do
// WhatsApp em Conexões). O painel da Luvela lê daqui a etiqueta "Em Conexões" e o contexto que vai junto da mensagem.
import { useEffect, useMemo, useSyncExternalStore } from 'react'
import { useLocation } from 'react-router-dom'
import { screenOnly } from './assistant'
import { screenFromPath } from './screens'
import type { MiraContext, Screen } from './screens'

interface Declaration {
  context: MiraContext
}

// As telas montadas agora, na ordem em que se declararam: vale a mais recente.
const declared: Declaration[] = []
const listeners = new Set<() => void>()
let current: MiraContext | null = null

function publish() {
  current = declared.at(-1)?.context ?? null
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

/**
 * A tela diz onde o dono está: `useMiraScreen('conexoes')`, ou com a coisa aberta nela,
 * `useMiraScreen({ screen: 'conexoes', entityType: 'connector', entityId: 'whatsapp' })`. Vale enquanto a tela está
 * montada. Tela que não chama nada continua com a etiqueta certa: o endereço já diz qual é.
 */
export function useMiraScreen(context: Screen | MiraContext | null | undefined): void {
  const value = typeof context === 'string' ? screenOnly(context) : context
  const screen = value?.screen
  const entityType = value?.entityType
  const entityId = value?.entityId

  useEffect(() => {
    if (!screen) return
    // Tipo e id vão juntos ou nenhum dos dois (o servidor recusa um sem o outro).
    const entry: Declaration = {
      context: entityType && entityId ? ({ screen, entityType, entityId } as MiraContext) : screenOnly(screen),
    }
    declared.push(entry)
    publish()
    return () => {
      const index = declared.indexOf(entry)
      if (index >= 0) declared.splice(index, 1)
      publish()
    }
  }, [screen, entityType, entityId])
}

/**
 * Onde o dono está agora: o que a tela aberta declarou ou, sem isso, a tela do endereço. Na troca de tela, a que está
 * saindo (ainda na animação) não conta: só vale o que é da tela do endereço novo. Fora das telas do app, `null`.
 */
export function useMiraContext(): MiraContext | null {
  const { pathname } = useLocation()
  const latest = useSyncExternalStore(subscribe, () => current, () => null)
  const here = screenFromPath(pathname)
  return useMemo(() => {
    if (!here) return null
    return latest?.screen === here ? latest : screenOnly(here)
  }, [latest, here])
}
