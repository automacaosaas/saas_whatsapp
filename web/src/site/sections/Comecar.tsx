import { RobotFace } from '../../components/robot/RobotFace'
import { fill } from '../brand'
import { Fio } from '../ui/Fio'
import { ChatBox } from './comecar/ChatBox'
import { CHAT_COPY } from './comecar/copy'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, SECTION } from './kit/tw'

/**
 * 09 · Começar, o chat (docs/MIRA_SITE.md, seção 4.11): o robô acima do título (o fio do nexo chega na antena dele),
 * "Por onde começamos?" e a caixa no formato da do app. HTML do servidor com o realce `chat`
 * (sections/comecar/chatClient.ts), sem React no navegador. Nada do que a pessoa escreve vai para a IA antes do
 * cadastro: o texto passa ao app pelo `sessionStorage` (handoff.ts).
 */
export function Comecar() {
  return (
    <section id="comecar" aria-labelledby="comecar-titulo" data-enhance="chat" className={SECTION}>
      {/* Contêiner de consulta: o ramo do fio (ui/Fio.tsx) mede daqui a distância do porto até o centro (`cqw`). */}
      <div className={`${CONTAINER} [container-type:inline-size]`}>
        <SectionHeader
          id="comecar"
          layout="center"
          title={CHAT_COPY.title}
          sub={fill(CHAT_COPY.sub)}
          before={
            <div data-chat-robot="" className="relative mb-6">
              <Fio section="comecar" kind="branch-chat" />
              <RobotFace size={112} variant="dots" className="h-[88px] w-[88px] md:h-[112px] md:w-[112px]" />
            </div>
          }
        />
        <ChatBox />
      </div>
    </section>
  )
}
