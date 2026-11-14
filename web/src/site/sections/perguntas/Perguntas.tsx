import { SITE_MODE } from '../../brand'
import type { SiteMode } from '../../brand'
import { SectionHeader } from '../../ui/SectionHeader'
import { faqItems } from './faq'

/** O grupo dos `<details>`: com o mesmo `name`, abrir uma pergunta fecha a outra (nativo, sem script). */
export const FAQ_GROUP = 'faq'

/**
 * Perguntas (spec v2, 2.8): uma coluna de `<details>` nativos, a primeira aberta. Cada linha é um cartão branco de
 * raio 18 e 64 px de altura mínima; o "+" perde a barra de pé quando a pergunta abre (200 ms).
 *
 * - Funciona sem JavaScript. O realce `faq` (enhance/faq.ts) só faz a âncora `#instalar` abrir a pergunta dela.
 * - Oito perguntas no build do app, sete na vitrine (perguntas/faq.ts).
 */
export function Perguntas({ mode = SITE_MODE }: { mode?: SiteMode }) {
  return (
    <section id="perguntas" aria-labelledby="perguntas-titulo" data-enhance="reveal">
      <div className="wrap secao">
        <SectionHeader id="perguntas" label="Perguntas" title={['Ficou alguma dúvida?', 'A gente responde.']} align="center" />
        <div data-enhance="faq" data-reveal="" className="mx-auto mt-12 grid max-w-[720px] gap-3">
          {faqItems(mode).map((item, index) => (
            <details key={item.q} id={item.id} name={FAQ_GROUP} open={index === 0} className="group rounded-[18px] bg-branco [box-shadow:var(--fio-claro),var(--sombra-1)]">
              <summary className="flex min-h-[64px] list-none items-center justify-between gap-4 rounded-[18px] px-5 py-3.5 md:px-6 [&::-webkit-details-marker]:hidden">
                <h3 className="m-0 font-serif text-[21px] font-normal leading-[1.25] text-noite">{item.q}</h3>
                <span aria-hidden="true" className="relative h-4 w-4 flex-none text-noite">
                  <span className="absolute left-0 top-[7px] h-0.5 w-4 rounded-full bg-current" />
                  <span className="absolute left-[7px] top-0 h-4 w-0.5 rounded-full bg-current transition-transform duration-200 ease-ui group-open:scale-y-0" />
                </span>
              </summary>
              <p className="m-0 px-5 pb-5 text-texto md:px-6">{item.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  )
}
