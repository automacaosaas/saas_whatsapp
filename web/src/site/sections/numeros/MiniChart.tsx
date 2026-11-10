import type { ChartKind, SiteMetric } from '../../metrics'

/**
 * Os minigráficos dos cartões do 04 (docs/MIRA_SITE.md, seção 4.6). Desenhos (`aria-hidden`): o sentido está no texto
 * do cartão. Animam uma vez quando o realce `reveal` traz o cartão de `reveal-pending` para `is-visible` (transições, sem
 * keyframes); já à vista, sem script ou com menos movimento, ficam parados no fim. Os valores nunca "contam" a partir do zero.
 */

const SLIDE =
  'transition-transform delay-200 duration-[600ms] ease-mira [.reveal-pending:not(.is-visible)_&]:-translate-x-full'
const POP =
  'transition-[opacity,transform] duration-[260ms] ease-mira [.reveal-pending:not(.is-visible)_&]:scale-[.4] [.reveal-pending:not(.is-visible)_&]:opacity-0'
const GROW =
  'origin-left transition-transform duration-[420ms] ease-mira [.reveal-pending:not(.is-visible)_&]:scale-x-0'

const TICK_LABEL = 'font-mono text-[12px] leading-none text-[#5E5D56]'

/** Linha de 0 a 10 s: "pedido" no zero e a marca dos recibos no tempo medido, que desliza uma vez. */
function Timeline({ seconds }: { seconds: number }) {
  const scale = Math.max(10, Math.ceil(seconds))
  const at = Math.min(100, (seconds / scale) * 100)
  return (
    <div className="relative h-[58px]">
      <div className="absolute left-0 right-0 top-[14px] border-t border-dotted border-[#7A7970]" />
      {Array.from({ length: scale + 1 }, (_, i) => (
        <span
          key={i}
          className={`absolute top-[10px] w-px bg-[#7A7970] ${i % 5 === 0 ? 'h-[9px]' : 'h-[5px] translate-y-[2px]'}`}
          style={{ left: `${(i / scale) * 100}%` }}
        />
      ))}
      <span className="absolute left-0 top-[10px] -ml-[4px] h-[9px] w-[9px] rounded-full border border-[#0B1530] bg-[#E8E7E1]" />
      <div className="absolute left-0 right-0 top-0 h-[30px] overflow-hidden">
        <div className={`absolute left-0 top-0 h-full ${SLIDE}`} style={{ width: `${at}%` }}>
          <span className="absolute left-0 right-0 top-[14px] h-[2px] -translate-y-1/2 bg-[#2563EB]" />
          <span className="absolute right-0 top-[14px] -mr-[6px] h-3 w-3 -translate-y-1/2 rounded-full bg-[#2563EB] ring-4 ring-[#2563EB]/20" />
        </div>
      </div>
      <span className={`${TICK_LABEL} absolute left-0 top-[36px]`}>pedido</span>
      <span className={`${TICK_LABEL} absolute top-[36px] -translate-x-1/2`} style={{ left: `${at}%` }}>
        recibos
      </span>
      <span className={`${TICK_LABEL} absolute right-0 top-[36px]`}>{scale} s</span>
    </div>
  )
}

/** Uma onda de pontos (o áudio) que vira uma linha de texto (a transcrição). */
function Wave() {
  const heights = [6, 12, 9, 16, 10, 18, 8, 14, 11, 17, 7, 12, 9, 6]
  return (
    <div className="flex h-[58px] items-center gap-3">
      <div className="flex items-center gap-[3px]">
        {heights.map((h, i) => (
          <span
            key={i}
            className={`w-[4px] rounded-full bg-[#2563EB] ${POP}`}
            style={{ height: h, transitionDelay: `${i * 35}ms` }}
          />
        ))}
      </div>
      <span className="font-mono text-[12px] text-[#5E5D56]">→</span>
      <div className="flex-1 space-y-[6px]">
        <span className={`block h-[6px] w-[92%] rounded-full bg-[#0B1530]/80 ${GROW}`} style={{ transitionDelay: '560ms' }} />
        <span className={`block h-[6px] w-[64%] rounded-full bg-[#0B1530]/50 ${GROW}`} style={{ transitionDelay: '680ms' }} />
      </div>
    </div>
  )
}

/** "</>" (o arquivo XML) que vira uma linha de tabela (a nota guardada). */
function XmlToRow() {
  return (
    <div className="flex h-[58px] items-center gap-3">
      <span className={`rounded-md border border-[#7A7970] bg-[#F2F1EC] px-1.5 py-1 font-mono text-[13px] leading-none text-[#0B1530] ${POP}`}>
        {'</>'}
      </span>
      <span className="font-mono text-[12px] text-[#5E5D56]">→</span>
      <div className="grid flex-1 grid-cols-[1.2fr_1fr_0.9fr] gap-[3px] rounded-md border border-[#CFCEC6] bg-white p-[3px]">
        {[0, 1, 2].map((i) => (
          <span key={i} className="flex h-[22px] items-center rounded-[3px] bg-[#F5F8FC] px-1.5">
            <span
              className={`block h-[5px] rounded-full ${i === 2 ? 'w-full bg-[#10B981]' : 'w-[80%] bg-[#0B1530]/60'} ${GROW}`}
              style={{ transitionDelay: `${260 + i * 120}ms` }}
            />
          </span>
        ))}
      </div>
    </div>
  )
}

export function MiniChart({ kind, metric }: { kind: ChartKind; metric: SiteMetric }) {
  return (
    <div aria-hidden="true">
      {kind === 'timeline' ? <Timeline seconds={metric.value ?? 10} /> : kind === 'wave' ? <Wave /> : <XmlToRow />}
    </div>
  )
}
