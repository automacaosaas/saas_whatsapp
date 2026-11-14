import { COLORS } from '../../brand'
import { EMPRESAS } from '../../data/cenario'
import { Icon } from '../../ui/Icon'
import { PhysicalCard } from '../../ui/PhysicalCard'
import { Pill } from '../../ui/Pill'
import { SceneTag } from '../../ui/SceneTag'
import { SectionHeader } from '../../ui/SectionHeader'
import { FACTS, GAP } from './facts'
import { CRESCENT_PATH, MOON, MOON_VIEWBOX, UNKNOWN_DOTS_PATH, UNKNOWN_RINGS_PATH, WAVE_PATHS } from './moon'

/**
 * A lua que enche (spec v2, 2.5). O crescente é a lua de pontos da marca; cada informação acende uma onda de pontos no
 * lado da noite; o que ela ainda não sabe são pontos ocos. A luz urucum é a única luz quente desta seção
 * (`data-light="cerebro"`). Desenho: quem fala é o contador, logo abaixo.
 */
function Moon() {
  const dots = { fill: 'none', strokeLinecap: 'round' } as const
  return (
    <figure data-moon="" data-facts={FACTS.length} className="group/moon m-0 flex flex-col items-center gap-3.5">
      <svg viewBox={MOON_VIEWBOX} className="h-[220px] w-[220px] overflow-visible md:h-[270px] md:w-[270px]" aria-hidden="true" focusable="false">
        <circle r={MOON.r + 1.5} fill="none" stroke={COLORS.tracejado} strokeWidth={0.8} strokeDasharray="1.6 3.2" />
        <path {...dots} d={CRESCENT_PATH} stroke={COLORS.noite} strokeWidth={MOON.dotR * 2} />
        <g {...dots} stroke={COLORS.anil} strokeOpacity={0.5} strokeWidth={MOON.fillR * 2}>
          {WAVE_PATHS.map((d, index) => (
            <path key={index} data-moon-wave={index + 1} d={d} />
          ))}
          <path
            data-moon-wave={FACTS.length + 1}
            d={UNKNOWN_DOTS_PATH}
            className="scale-[.85] opacity-0 group-data-[facts='6']/moon:scale-100 group-data-[facts='6']/moon:opacity-100"
          />
        </g>
        <path
          data-moon-rings=""
          d={UNKNOWN_RINGS_PATH}
          fill="none"
          stroke={COLORS.linhaForte}
          strokeOpacity={0.7}
          strokeWidth={0.6}
          className="group-data-[facts='6']/moon:opacity-0"
        />
        <circle cx={MOON.light.x} cy={MOON.light.y} r={MOON.light.r} fill={COLORS.urucum} data-light="cerebro" />
      </svg>
      <figcaption className="t-label text-apagado">
        Cérebro · <span data-moon-n="" className="text-noite">{FACTS.length}</span> informações
      </figcaption>
    </figure>
  )
}

const ROW = 'grid gap-x-3 gap-y-0.5 border-b border-linha/40 px-0.5 py-2.5 text-[15px] leading-[1.45] text-texto min-[420px]:grid-cols-[1fr_auto] min-[420px]:items-baseline'

/**
 * O Cérebro (spec v2, 2.5): quanto mais o dono conta, mais ela sabe, e cada informação guarda a origem.
 *
 * - O HTML do servidor é o estado final: cinco informações, a lua cheia até a quinta onda, os pontos ocos do que
 *   falta. Sem JavaScript, o botão "Me contar" some (`data-js-only`).
 * - Com o realce `cerebro` (cerebroClient.ts): ao entrar na tela, uma vez, cada linha chega e se resolve de 0s e 1s
 *   na frase dela, com a onda de pontos da lua e o contador; "Me contar" resolve a sexta informação.
 * - O estado escondido de antes da entrada é o atributo `data-off` (linhas e ondas), que só o realce põe.
 */
export function Cerebro() {
  return (
    <section id="cerebro" aria-labelledby="cerebro-titulo" data-enhance="reveal cerebro">
      <div className="wrap secao grid gap-12 xl:grid-cols-[520px_minmax(0,1fr)] xl:items-center xl:gap-10">
        <SectionHeader
          id="cerebro"
          label="Cérebro"
          title={['Quanto mais você conta,', 'mais ela sabe.']}
          sub="Cada informação fica guardada com a origem: da conversa, do site ou de uma nota. Você confere, corrige ou apaga quando quiser."
        />
        <div
          data-cerebro-art=""
          className="grid justify-items-center gap-8 md:grid-cols-[auto_minmax(0,400px)] md:items-center md:justify-center md:gap-8 [&_[data-moon-wave]]:transition-[opacity,transform] [&_[data-moon-wave]]:duration-500 [&_[data-moon-wave]]:ease-pop [&_[data-off]]:opacity-0 [&_li]:transition-[opacity,transform] [&_li]:duration-[350ms] [&_li]:ease-ui [&_li[data-off]]:translate-y-1.5 [&_path[data-off]]:scale-[.85]"
        >
          <Moon />
          <div className="w-full max-w-[400px]">
            <div data-reveal="">
              <SceneTag />
            </div>
            <PhysicalCard material="branco" thickness={2} elevation={2} className="mt-3 px-4 pb-2 pt-4">
              <div className="flex items-center gap-2.5 border-b border-linha/60 pb-3">
                <span className="lv-icon-tile lv-icon-tile--anil">
                  <Icon name="brain" size={18} />
                </span>
                <p className="m-0 text-[15px] font-semibold leading-tight text-noite">
                  Cérebro
                  <span className="block text-[12px] font-normal leading-snug text-apagado">{EMPRESAS.clinicaSorriso.nome}</span>
                </p>
              </div>
              <ul className="m-0 list-none p-0" data-facts-list="">
                {FACTS.map((fact) => (
                  <li key={fact.text} data-fact="" className={ROW}>
                    <span data-fact-text="">{fact.text}</span>
                    <span data-fact-source="" className="t-mono text-apagado">
                      {fact.source}
                    </span>
                  </li>
                ))}
                <li data-fact-gap="" className={`${ROW} rounded-[10px] border-b-0 min-[420px]:!items-center`}>
                  <span data-fact-text="" className="text-apagado [[data-fact]>&]:text-texto">
                    {GAP.text}
                  </span>
                  <Pill as="button" tone="noite" data-me-contar="" data-js-only="" className="justify-self-start px-4 text-[14px] max-[419px]:mt-1.5">
                    {GAP.action}
                  </Pill>
                </li>
              </ul>
            </PhysicalCard>
            <p role="status" data-cerebro-status="" className="sr-only" />
          </div>
        </div>
      </div>
    </section>
  )
}
