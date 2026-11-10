import { fill } from '../brand'
import { LEARNING_COPY, LEARNING_FEATURES } from '../data/features'
import { SectionHeader } from './kit/SectionHeader'
import { CONTAINER, SECTION } from './kit/tw'
import { MANIFESTO, SNOWBALL_TAGS, TAG_AT, snowballDots } from './porque/snowball'

/**
 * 01 · Por quê (docs/MIRA_SITE.md, seção 4.3): o manifesto com a capitular nas cantoneiras e o gráfico "bola de neve".
 * Estática. O gráfico se desenha uma vez quando o realce `reveal` traz o bloco de `reveal-pending` para `is-visible`;
 * sem script, com menos movimento ou já à vista na chegada, ele aparece desenhado.
 */

// A capitular: o "T" em `accent`, 3 linhas de altura (2 no celular), dentro das quatro cantoneiras do Antimetal. Feita
// com ::first-letter: o texto continua inteiro para o leitor de tela ("Tocar", não "T" + "ocar"). As cantoneiras são
// oito traços de 8 × 1 px no fundo da letra. Escrito por extenso: o Tailwind só gera a classe que lê inteira.
const DROP_CAP = [
  'first-letter:float-left first-letter:mr-3 first-letter:mt-[0.1em] first-letter:px-[0.16em] first-letter:pb-[0.04em] first-letter:pt-[0.1em]',
  'first-letter:font-serif first-letter:text-[2.75em] first-letter:leading-[0.84] first-letter:text-[#D9481C] md:first-letter:text-[3.85em]',
  'first-letter:[background:linear-gradient(#7A7970,#7A7970)_left_top/8px_1px_no-repeat,linear-gradient(#7A7970,#7A7970)_left_top/1px_8px_no-repeat,linear-gradient(#7A7970,#7A7970)_right_top/8px_1px_no-repeat,linear-gradient(#7A7970,#7A7970)_right_top/1px_8px_no-repeat,linear-gradient(#7A7970,#7A7970)_left_bottom/8px_1px_no-repeat,linear-gradient(#7A7970,#7A7970)_left_bottom/1px_8px_no-repeat,linear-gradient(#7A7970,#7A7970)_right_bottom/8px_1px_no-repeat,linear-gradient(#7A7970,#7A7970)_right_bottom/1px_8px_no-repeat]',
].join(' ')

const DOTS = snowballDots()
// Antes de o bloco entrar (o realce `reveal` marcou `reveal-pending`), cada ponto está encolhido e transparente; ao
// entrar (`is-visible`), aparece com o atraso dele: a curva se desenha. Já à vista, sem script ou com menos movimento,
// o realce nunca marca o bloco, e o gráfico fica desenhado.
const DRAW =
  'transition-[opacity,transform] duration-[260ms] ease-mira [.reveal-pending:not(.is-visible)_&]:scale-[.4] [.reveal-pending:not(.is-visible)_&]:opacity-0'
const AXIS_LABEL = 'font-mono text-[12px] uppercase leading-none tracking-[0.08em] text-[#5E5D56]'

function SnowballChart() {
  return (
    <figure aria-hidden="true" className="m-0">
      <div className="relative h-[220px] w-full md:h-[280px] xl:h-[420px]">
        {/* Rótulo do eixo y, girado. */}
        <p className={`${AXIS_LABEL} absolute bottom-[34px] left-0 origin-bottom-left translate-x-[13px] -rotate-90 whitespace-nowrap`}>
          {fill('O que {nome} sabe da empresa')}
        </p>
        {/* A área do gráfico: eixos tracejados com marcas, a curva de pontos e as etiquetas. */}
        <div className="absolute bottom-[30px] left-[30px] right-1 top-1 border-b border-l border-dashed border-[#7A7970]">
          {[0.2, 0.4, 0.6, 0.8].map((at) => (
            <span key={`x${at}`} className="absolute bottom-[-5px] h-[5px] w-px bg-[#7A7970]" style={{ left: `${at * 100}%` }} />
          ))}
          {[0.25, 0.5, 0.75].map((at) => (
            <span key={`y${at}`} className="absolute left-[-5px] h-px w-[5px] bg-[#7A7970]" style={{ bottom: `${at * 100}%` }} />
          ))}
          {DOTS.map((d, i) => (
            <span
              key={`${d.x}-${d.y}`}
              className={`absolute -mb-[2.5px] -ml-[2.5px] h-[5px] w-[5px] rounded-full ${
                i === DOTS.length - 1 ? 'bg-[#D9481C]' : i % 5 === 4 ? 'bg-[#2563EB]' : 'bg-[#0B1530]'
              } ${DRAW}`}
              style={{ left: `${d.x}%`, bottom: `${d.y}%`, transitionDelay: `${Math.round((1200 * i) / DOTS.length)}ms` }}
            />
          ))}
          {TAG_AT.map(({ dot, side }, i) => {
            const d = DOTS[dot]
            // Sem `transform` na posição: a animação de entrada usa o `transform` (escala) sozinha.
            const place = side === 'right' ? { left: `${d.x}%` } : { right: `${Math.round((100 - d.x) * 10) / 10}%` }
            return (
              <span
                key={SNOWBALL_TAGS[i]}
                className={`absolute -mb-[11px] whitespace-nowrap rounded-full bg-[#F2F1EC] px-2.5 py-1 text-[12px] font-medium leading-[14px] text-[#26282E] shadow-[0_1px_2px_rgba(11,21,48,.08)] ring-1 ring-[#CFCEC6] md:text-[13px] ${
                  side === 'right' ? 'ml-3' : 'mr-3'
                } ${DRAW}`}
                style={{ ...place, bottom: `${d.y}%`, transitionDelay: `${1200 + 120 * i}ms` }}
              >
                {SNOWBALL_TAGS[i]}
              </span>
            )
          })}
        </div>
        <p className={`${AXIS_LABEL} absolute bottom-0 left-[30px]`}>Tempo de uso</p>
      </div>
      <figcaption className="mt-3 pl-[30px] font-mono text-[12px] leading-[1.3] text-[#5E5D56]">Ilustração, sem escala.</figcaption>
    </figure>
  )
}

export function PorQue() {
  const last = LEARNING_FEATURES.nightly ? `${MANIFESTO[2]} ${LEARNING_COPY.nightly}` : MANIFESTO[2]
  return (
    <section id="por-que" aria-labelledby="por-que-titulo" data-enhance="reveal" className={SECTION}>
      <div className={CONTAINER}>
        <SectionHeader id="por-que" title="Por quê" titleHidden />
        <div className="mt-10 grid gap-12 md:mt-12 xl:grid-cols-12 xl:items-center xl:gap-6">
          <div className="order-2 xl:order-1 xl:col-span-5" data-reveal="">
            <SnowballChart />
          </div>
          <div className="order-1 space-y-5 font-serif text-[21px] leading-[1.45] text-[#0B1530] md:space-y-6 md:text-[24px] md:leading-[1.42] xl:order-2 xl:col-span-6 xl:col-start-7 xl:text-[28px] xl:leading-[1.4]">
            <p className={DROP_CAP}>{fill(MANIFESTO[0])}</p>
            <p>{fill(MANIFESTO[1])}</p>
            <p>{fill(last)}</p>
          </div>
        </div>
      </div>
    </section>
  )
}
