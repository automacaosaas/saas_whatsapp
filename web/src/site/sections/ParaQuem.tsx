import { Mic } from 'lucide-react'
import { fill } from '../brand'
import { PersonaAvatar } from '../avatars/Avatar'
import { PERSONAS } from '../data/personas'
import { AgentRow, OwnerBubble, ReceiptLine, VoiceMarkLook } from '../mock/ui'
import { EXAMPLE_CARDS } from './paraquem/examples'
import type { ExampleCard } from './paraquem/examples'
import { Chip } from './kit/parts'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, SECTION } from './kit/tw'

/**
 * 02 · Para quem (docs/MIRA_SITE.md, seção 4.4): três cartões de exemplo, cada um com uma conversa curta nas classes
 * do app. Estática (só revelam ao entrar). Pessoas e empresas fictícias; os recibos seguem o formato do app (e as
 * datas batem com o dia da semana: os pedidos foram feitos na segunda, 9 nov).
 */

export const PARA_QUEM_NOTE = 'Pessoas e empresas fictícias. Os recibos seguem o formato do app.'

/** As barrinhas do áudio num traço só (um nó, não catorze). */
const BARS = [5, 9, 6, 11, 8, 12, 7, 10, 6, 9, 5, 8, 11, 7]
const BARS_D = BARS.map((h, i) => `M${1 + i * 4} ${(14 - h) / 2}v${h}`).join('')

function AudioStrip({ duration }: { duration: string }) {
  return (
    <span className="mb-1 flex items-center gap-2 text-[13px] text-[#5B6B86]">
      <span aria-hidden="true" className="flex h-6 w-6 items-center justify-center rounded-full bg-white text-[#2563EB]">
        <Mic size={13} />
      </span>
      <svg aria-hidden="true" focusable="false" width={BARS.length * 4} height="14" viewBox={`0 0 ${BARS.length * 4} 14`}>
        <path d={BARS_D} stroke="#2563EB" strokeOpacity="0.6" strokeWidth="2" strokeLinecap="round" />
      </svg>
      <span className="tabular-nums">
        <span className="sr-only">Áudio de </span>
        {duration}
      </span>
    </span>
  )
}

function Card({ example }: { example: ExampleCard }) {
  const person = PERSONAS[example.persona]
  return (
    <li data-reveal="" className="flex flex-col rounded-[20px] border border-[#CFCEC6] bg-[#F2F1EC] p-4 md:p-5">
      <div className="flex items-center gap-3">
        <PersonaAvatar persona={example.persona} size={40} />
        <div className="min-w-0 flex-1">
          <h3 className="text-[15px] font-semibold leading-tight text-[#0B1530]">{person.name}</h3>
          <p className="mt-0.5 text-[13px] leading-tight text-[#5E5D56]">{person.business}</p>
        </div>
        <Chip tone="example" className="self-start">
          Exemplo
        </Chip>
      </div>
      <div className="mt-4 flex h-[176px] flex-col justify-end gap-3 overflow-hidden rounded-2xl bg-white p-3 ring-1 ring-black/5 xl:h-[188px]">
        <OwnerBubble who={person.name} after={example.voice ? <VoiceMarkLook /> : undefined}>
          {example.voice ? <AudioStrip duration={example.voice} /> : null}
          {example.ask}
        </OwnerBubble>
        <AgentRow>
          <ReceiptLine text={example.receipt} />
        </AgentRow>
      </div>
    </li>
  )
}

export function ParaQuem() {
  return (
    <section id="para-quem" aria-labelledby="para-quem-titulo" data-enhance="reveal" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader
          id="para-quem"
          title="Para quem toca o negócio no dia a dia."
          sub={fill('Salão, restaurante, delivery, clínica ou serviço: se você atende gente e cuida de tudo, {a nome} ajuda.')}
        />
        <ul className="mt-10 grid gap-4 md:mt-12 md:gap-6 xl:grid-cols-3">
          {EXAMPLE_CARDS.map((example) => (
            <Card key={example.persona} example={example} />
          ))}
        </ul>
        <p className="mt-5 font-mono text-[12px] leading-[1.3] text-[#5E5D56]">{PARA_QUEM_NOTE}</p>
      </div>
    </section>
  )
}
