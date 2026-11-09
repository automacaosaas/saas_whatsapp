import { registerSW } from 'virtual:pwa-register'
import { markUpdateReady } from './update'

/**
 * Liga o service worker (o código vai dentro do app, sem script solto na página, como pede a CSP do servidor).
 * A versão nova se instala sozinha em segundo plano e assume na hora; em vez de recarregar de surpresa no meio de algo,
 * a página mostra o aviso "Atualizar".
 */
export function startServiceWorker() {
  registerSW({ immediate: true, onNeedReload: markUpdateReady })
}
