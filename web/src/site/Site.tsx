import { SITE_MODE } from './brand'
import { MAIN_ID } from './data/sections'
import { Hero } from './sections/Hero'
import { Nav } from './sections/Nav'
import { Acao } from './sections/acao/Acao'
import { Cerebro } from './sections/cerebro/Cerebro'
import { Comecar } from './sections/comecar/Comecar'
import { Confianca } from './sections/confianca/Confianca'
import { Orbita } from './sections/orbita/Orbita'
import { Perguntas } from './sections/perguntas/Perguntas'
import { Planos } from './sections/planos/Planos'
import { Rodape } from './sections/rodape/Rodape'
import { Tudo } from './sections/tudo/Tudo'

/**
 * A página inteira, na ordem da spec v2 (D12): início, ação, órbita, tudo, cérebro, confiança, planos, perguntas,
 * começar. Renderizada só no servidor (`entry-server.tsx`): no navegador, só a ilha de "A Luvela em ação" hidrata.
 *
 * - O "Pular para o conteúdo" é o primeiro foco da página (`.skip-link` em site.css) e leva ao `<main>`.
 * - `data-site-mode` diz qual build é ("app" ou "vitrine"): os testes e o CSS podem ler.
 * - A primeira seção depois do herói (`#acao`) é a folha clara que sobe por cima dele (site.css).
 */
export function Site() {
  return (
    <>
      <a href={`#${MAIN_ID}`} className="skip-link">
        Pular para o conteúdo
      </a>
      <Nav />
      <main id={MAIN_ID} tabIndex={-1} data-site-mode={SITE_MODE}>
        <Hero />
        <Acao />
        <Orbita />
        <Tudo />
        <Cerebro />
        <Confianca />
        <Planos />
        <Perguntas />
        <Comecar />
      </main>
      <Rodape />
    </>
  )
}
