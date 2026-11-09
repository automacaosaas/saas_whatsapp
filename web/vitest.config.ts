import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// Separado do vite.config.ts para os testes não carregarem o plugin do PWA.
export default defineConfig({
  plugins: [react()],
  resolve: {
    // O módulo virtual do PWA só existe no build; nos testes, um substituto que não registra nada.
    alias: { 'virtual:pwa-register': '/src/test/pwaRegister.ts' },
  },
  // Um teste lê app/core/web_build.py (fora de web/) para conferir que as listas do front e do servidor batem.
  server: { fs: { allow: ['..'] } },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    // Digitar campo a campo no jsdom é lento em máquina carregada; 5 s (o padrão) derrubava testes que passam.
    testTimeout: 20_000,
  },
})
