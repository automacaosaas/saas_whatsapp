// Substituto de `virtual:pwa-register` nos testes (o módulo de verdade só existe no build do Vite).
import type { RegisterSWOptions } from 'vite-plugin-pwa/types'

export function registerSW(options: RegisterSWOptions = {}): (reloadPage?: boolean) => Promise<void> {
  void options
  return async () => {}
}
