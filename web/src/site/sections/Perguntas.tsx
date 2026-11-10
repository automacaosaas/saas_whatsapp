import { fill } from '../brand'
import { FAQ } from './perguntas/faq'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, SECTION } from './kit/tw'

/**
 * 08 · Perguntas (docs/MIRA_SITE.md, seção 4.10): acordeão com `details`/`summary` nativos (`name="faq"`: abrir uma
 * fecha a outra), sem JavaScript. A primeira vem aberta; a do celular tem `id="instalar"` no conteúdo (o realce `faq`
 * abre o item quando alguém chega por um link `#instalar`; sem ele, a página só rola até lá).
 */

export function Perguntas() {
  return (
    <section id="perguntas" aria-labelledby="perguntas-titulo" data-enhance="faq" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader id="perguntas" title="Antes de começar" sub="Respostas curtas para as dúvidas mais comuns." />
        <div className="mt-10 border-y border-[#CFCEC6] md:mt-12">
          {FAQ.map((item, i) => (
            <details key={item.q} name="faq" open={i === 0} className="group border-t border-[#CFCEC6] first:border-t-0">
              <summary
                className={`flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 rounded-sm py-4 [&::-webkit-details-marker]:hidden`}
              >
                {/* Sem título dentro do `summary`: alguns leitores de tela não deixam navegar por ele ali dentro. */}
                <span className="font-serif text-[19px] leading-[1.3] text-[#0B1530] md:text-[22px]">{fill(item.q)}</span>
                <span aria-hidden="true" className="w-4 shrink-0 text-center font-mono text-[18px] leading-none text-[#5E5D56]">
                  <span className="group-open:hidden">+</span>
                  <span className="hidden group-open:inline">−</span>
                </span>
              </summary>
              <div id={item.id} className="scroll-mt-8 pb-6 pr-8">
                <p className="max-w-[70ch] text-[16px] leading-[1.6] text-[#26282E]">{fill(item.a)}</p>
              </div>
            </details>
          ))}
        </div>
      </div>
    </section>
  )
}
