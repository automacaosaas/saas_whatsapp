import type { CSSProperties } from 'react'
import { RobotFace } from '../../../components/robot/RobotFace'
import { ReadyDot } from '../kit/parts'
import { HUB, NEXO_COPY, READY_NODES, SOON_NODES } from './nodes'
import type { DiagramPoint } from './nodes'

/**
 * O diagrama do nexo das Conexões (docs/MIRA_SITE.md, seção 4.7), como sai do servidor: o mesmo nexo do herói, agora
 * com nomes. No centro, o robô num anel tracejado (o Cérebro); em volta, os nós prontos (pílula `paper`, "Pronto" com a
 * bolinha verde) e os "em breve" (tracejados, sem bolinha, com a marca oficial do serviço).
 *
 * - A partir de 1024 px: o quadro largo (prontos num arco à esquerda e em cima, "em breve" à direita), com as ligações
 *   num SVG (`aria-hidden`): prontos em tinta a 30%, "em breve" tracejadas.
 * - Abaixo: vertical. O rosto no topo, uma espinha tracejada descendo por trás das pílulas, a divisória "Em breve".
 *
 * Os sinais (3 ciclos ao entrar na tela; um sinal ao passar o mouse ou focar uma pílula) são do realce
 * `conexoes/nexoClient.ts`; aqui, tudo parado (é também a versão com menos movimento e sem script).
 */

/**
 * A posição no quadro largo vai em variáveis CSS, e só as classes `lg:` a usam: abaixo de 1024 px o item fica no fluxo
 * (um `left`/`top` direto deslocaria o que é `relative`).
 */
const pos = (p: DiagramPoint) => ({ '--x': `${p.x}%`, '--y': `${p.y}%` }) as CSSProperties
const PLACE = 'lg:absolute lg:left-[var(--x)] lg:top-[var(--y)] lg:-translate-x-1/2 lg:-translate-y-1/2'

/** "Em breve" é sempre tracejado e em cinza (docs/MIRA_SITE.md, regra 1): a marca do serviço também, sem a cor dela. */
export const SOON_MARK_FILL = '#5E5D56'

export function NexoDiagram() {
  return (
    <div data-nexo="" className="relative mt-10 md:mt-12 lg:h-[460px]">
      {/* As ligações (quadro largo). */}
      <svg
        aria-hidden="true"
        data-nexo-lines=""
        className="pointer-events-none absolute inset-0 hidden h-full w-full lg:block"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
      >
        {READY_NODES.map((n) => (
          <line
            key={n.id}
            x1={n.at.x}
            y1={n.at.y}
            x2={HUB.x}
            y2={HUB.y}
            stroke="#0B1530"
            strokeOpacity="0.3"
            strokeWidth="1"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        {SOON_NODES.map((n) => (
          <line
            key={n.id}
            x1={n.at.x}
            y1={n.at.y}
            x2={HUB.x}
            y2={HUB.y}
            stroke="#7A7970"
            strokeWidth="1"
            strokeDasharray="4 5"
            vectorEffect="non-scaling-stroke"
          />
        ))}
      </svg>

      {/* A espinha (vertical, abaixo de 1024 px): passa por trás das pílulas e aparece nos vãos. */}
      <span
        aria-hidden="true"
        data-nexo-spine=""
        className="pointer-events-none absolute bottom-7 left-1/2 top-[60px] border-l border-dashed border-[#7A7970] lg:hidden"
      />

      {/* O centro: o robô, o Cérebro da empresa. */}
      <div
        data-nexo-hub=""
        className={`relative z-10 mx-auto flex h-[120px] w-[120px] items-center justify-center rounded-full border border-dashed border-[#7A7970] bg-[#E8E7E1] ${PLACE}`}
        style={pos(HUB)}
      >
        <RobotFace size={72} variant="dots" />
        <span
          aria-hidden="true"
          className="absolute -bottom-7 left-1/2 -translate-x-1/2 whitespace-nowrap font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56]"
        >
          {NEXO_COPY.hub}
        </span>
      </div>

      <h3 className="sr-only">{NEXO_COPY.liveTitle}</h3>
      <ul className="relative z-10 mx-auto mt-14 grid max-w-[560px] gap-3 md:max-w-none md:grid-cols-2 md:gap-x-16 lg:static lg:mt-0 lg:block">
        {READY_NODES.map((n) => {
          const Icon = n.icon
          return (
            <li
              key={n.id}
              data-nexo-node={n.id}
              className={`grid grid-cols-[36px_minmax(0,1fr)_auto] items-center gap-x-3 gap-y-0.5 rounded-2xl bg-[#F2F1EC] px-3 py-2.5 shadow-[inset_0_1px_0_rgba(255,255,255,.7),0_1px_2px_rgba(11,21,48,.06),0_8px_24px_-12px_rgba(11,21,48,.18)] ring-1 ring-[#CFCEC6] ${PLACE} lg:z-10 lg:w-[248px]`}
              style={pos(n.at)}
            >
              <span className="row-span-2 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white text-[#0B1530] ring-1 ring-black/5">
                <Icon size={18} aria-hidden="true" />
              </span>
              {/* O nome e o "Pronto" na mesma linha e o detalhe embaixo, em toda a largura; a ordem de leitura continua
                  nome, detalhe, "Pronto" (o invólucro é `display: contents`). */}
              <span className="contents">
                <span className="col-start-2 row-start-1 min-w-0 text-[14px] font-semibold leading-tight text-[#0B1530]">{n.name}</span>
                <span className="col-span-2 col-start-2 row-start-2 text-[13px] leading-tight text-[#5E5D56]">{n.detail}</span>
              </span>
              <span className="col-start-3 row-start-1 flex shrink-0 items-center gap-1.5 font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#065F46]">
                <ReadyDot />
                {NEXO_COPY.liveTag}
              </span>
            </li>
          )
        })}
      </ul>

      <p
        aria-hidden="true"
        className="relative z-10 mx-auto my-6 w-fit bg-[#E8E7E1] px-3 font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56] lg:hidden"
      >
        {NEXO_COPY.soonTag}
      </p>

      <h3 className="sr-only">{NEXO_COPY.soonTitle}</h3>
      <ul className="relative z-10 mx-auto grid max-w-[560px] gap-3 md:max-w-none md:grid-cols-2 md:gap-x-16 lg:static lg:block">
        {SOON_NODES.map((n) => (
          <li
            key={n.id}
            data-nexo-soon={n.id}
            className={`flex items-center gap-3 rounded-2xl border border-dashed border-[#7A7970] bg-[#E8E7E1] px-3 py-2.5 ${PLACE} lg:z-10 lg:w-[248px]`}
            style={pos(n.at)}
          >
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white ring-1 ring-black/5">
              <svg aria-hidden="true" focusable="false" viewBox="0 0 24 24" width="18" height="18" fill={SOON_MARK_FILL}>
                <path d={n.mark.path} />
              </svg>
            </span>
            <span className="min-w-0 flex-1 text-[14px] font-semibold leading-tight text-[#5E5D56]">{n.name}</span>
            <span className="shrink-0 font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56]">
              {NEXO_COPY.soonTag}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
