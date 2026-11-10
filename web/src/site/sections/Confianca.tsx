import { fill } from '../brand'
import { LEARNING_FEATURES } from '../data/features'
import { Island } from '../Island'
import { NETWORK_POINT, TRUST_POINTS } from './confianca/points'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, SECTION } from './kit/tw'

/**
 * 06 · Confiança, segurança e privacidade (docs/MIRA_SITE.md, seção 4.8). A cena S6 com os quatro passos é a ilha
 * `confianca` (mock/S6Confianca.tsx); os seis pontos são HTML do servidor. O sétimo ponto (o que cada ramo já sabe)
 * só entra quando a rede de ramos estiver ligada para os clientes (data/features.ts).
 */

export function Confianca() {
  const points = LEARNING_FEATURES.network ? [...TRUST_POINTS, NETWORK_POINT] : TRUST_POINTS
  return (
    <section id="confianca" aria-labelledby="confianca-titulo" data-enhance="reveal" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader
          id="confianca"
          title="Uma IA que pergunta antes."
          sub={fill('{A nome} só faz sem perguntar o que é seu e tem volta. O resto, {ela} prepara e espera o seu ok.')}
        />
        <div className="mt-10 grid gap-12 md:mt-12 lg:grid-cols-12 lg:gap-6">
          <div className="mx-auto w-full max-w-[640px] lg:col-span-6 lg:mx-0">
            <Island name="confianca" />
          </div>
          <ul aria-label="Como funciona a segurança" className="grid content-start gap-x-6 sm:grid-cols-2 lg:col-span-6">
            {points.map((point) => (
              <li key={point.title} data-reveal="" className="border-t border-[#CFCEC6] py-5">
                <h3 className="text-[16px] font-semibold leading-snug text-[#0B1530]">{point.title}</h3>
                <p className="mt-1.5 text-[15px] leading-[1.55] text-[#5E5D56]">{fill(point.text)}</p>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  )
}
