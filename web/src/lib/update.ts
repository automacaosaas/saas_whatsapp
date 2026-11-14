import { useSyncExternalStore } from 'react'

// Versão nova da Luvela já instalada pelo service worker, com esta página ainda rodando a antiga.
let ready = false
const listeners = new Set<() => void>()

/** Chamado pelo service worker quando a versão nova assume. */
export function markUpdateReady() {
  if (ready) return
  ready = true
  listeners.forEach((listener) => listener())
}

/** `true` depois que chegou uma versão nova: a tela mostra o aviso "Atualizar". */
export function useUpdateReady(): boolean {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
    () => ready,
    () => false,
  )
}
