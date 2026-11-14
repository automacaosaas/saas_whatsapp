import '@testing-library/jest-dom/vitest'
import { cleanup, configure } from '@testing-library/react'
import { MotionGlobalConfig } from 'motion/react'
import { afterEach } from 'vitest'
import { forgetCompanyProfile } from '../lib/company'
import { forgetSpokenAlerts } from '../lib/meter'

// Os testes olham o resultado, não o movimento: animações terminam na hora.
MotionGlobalConfig.skipAnimations = true

// Com a máquina ocupada, 1 s (o padrão) é pouco para "esperar aparecer"; quem passa não fica mais lento. Com a suíte
// inteira rodando em paralelo (70 arquivos) ao lado do backend, uma tela pesada passou dos 4 s: 8 s dá folga.
configure({ asyncUtilTimeout: 8000 })

// O jsdom não mede nem rola nada. Os componentes só precisam que essas funções existam.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
}
Element.prototype.scrollTo ??= () => {}
Element.prototype.scrollIntoView ??= () => {}
Element.prototype.setPointerCapture ??= () => {}

afterEach(() => {
  cleanup()
  // O perfil da empresa é um só para o app inteiro (lib/company.ts): um teste não herda o do anterior.
  forgetCompanyProfile()
  // O aviso falado da lua é uma vez por limiar por mês (lib/meter.ts): cada teste começa sem nada dito.
  forgetSpokenAlerts()
})
