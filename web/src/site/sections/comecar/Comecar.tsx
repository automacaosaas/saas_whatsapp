import { SITE_MODE } from '../../brand'
import type { SiteMode } from '../../brand'
import { MainCta } from '../../ui/MainCta'
import { SectionHeader } from '../../ui/SectionHeader'
import { ChatBox } from './ChatBox'
import { Envelope } from './Envelope'
import { HELLO, TITLES } from './copy'

/**
 * Começar (spec v2, 2.9): ela se apresenta, e a página termina numa ação só.
 *
 * - O envelope noite abre com a rolagem e solta o cartão com o rosto da Luvela, que se apresenta como uma IA e dá uma
 *   piscadela (comecar/Envelope.tsx e faceClient.ts). O envelope é desenho; a frase dela vem repetida em texto de
 *   verdade logo acima do título.
 * - Build do app: "Por onde começamos?", a caixa do primeiro pedido, as sugestões, o botão e "Entrar". O texto vai
 *   junto para o cadastro pelo `sessionStorage` (chatClient.ts, handoff.ts).
 * - Vitrine: "Pode deixar, eu fico de olho." e o estado "Abre em breve" com o link "Ver a Luvela em ação". Sem caixa,
 *   sem sugestões, sem nota: nada é guardado nem enviado.
 */
export function Comecar({ mode = SITE_MODE }: { mode?: SiteMode }) {
  const app = mode === 'app'
  return (
    <section id="comecar" aria-labelledby="comecar-titulo" data-enhance={app ? 'reveal chat' : 'reveal'}>
      <div className="wrap secao flex flex-col items-center">
        <Envelope />
        <p className="sr-only">{HELLO}</p>
        <SectionHeader id="comecar" title={[TITLES[mode]]} align="center" className="mt-10" />
        {app ? <ChatBox /> : <MainCta place="comecar" mode={mode} className="mt-8" />}
      </div>
    </section>
  )
}
