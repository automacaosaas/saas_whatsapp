import '@fontsource-variable/plus-jakarta-sans'
// A Newsreader (só o peso 400, latin): os quatro momentos da marca no app (brand/tokens/typography.md).
import '@fontsource/newsreader/latin-400.css'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { startServiceWorker } from './lib/pwa'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

startServiceWorker()
