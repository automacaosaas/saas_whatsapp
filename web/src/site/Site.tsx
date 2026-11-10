import { MAIN_ID } from './data/sections'
import { Comecar } from './sections/Comecar'
import { ComoFunciona } from './sections/ComoFunciona'
import { Conexoes } from './sections/Conexoes'
import { Confianca } from './sections/Confianca'
import { Footer } from './sections/Footer'
import { Hero } from './sections/Hero'
import { Nav } from './sections/Nav'
import { Numeros } from './sections/Numeros'
import { ParaQuem } from './sections/ParaQuem'
import { Perguntas } from './sections/Perguntas'
import { Planos } from './sections/Planos'
import { PorQue } from './sections/PorQue'

/**
 * A página inteira, na ordem de docs/MIRA_SITE.md, seção 3. Renderizada só no servidor (`entry-server.tsx`): no
 * navegador, só as ilhas das cenas hidratam (anexo A.1.2). Frente PLAT.
 *
 * - O "Pular para o conteúdo" é o primeiro foco da página (estilo `.skip-link` em site.css) e leva ao `<main>`.
 * - O `<main>` é a raiz do fio do nexo (`data-enhance="fio"`, enhance/fio.ts): o fio passa por todas as seções.
 */
export function Site() {
  return (
    <>
      <a href={`#${MAIN_ID}`} className="skip-link">
        Pular para o conteúdo
      </a>
      <Nav />
      <main id={MAIN_ID} tabIndex={-1} data-enhance="fio">
        <Hero />
        <PorQue />
        <ParaQuem />
        <ComoFunciona />
        <Numeros />
        <Conexoes />
        <Confianca />
        <Planos />
        <Perguntas />
        <Comecar />
      </main>
      <Footer />
    </>
  )
}
