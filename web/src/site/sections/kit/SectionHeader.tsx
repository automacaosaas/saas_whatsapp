import type { ReactNode } from 'react'
import { sectionLabel } from '../../data/sections'
import type { SectionId } from '../../data/sections'
import { H2, LABEL } from './tw'

/**
 * O porto do fio do nexo (docs/MIRA_SITE.md, seção 7): anel de 8 px no começo do rótulo de cada seção e de cada
 * capítulo. Acende (azul cheio) quando o fio chega: o realce do fio põe `is-lit` nele ou na seção. Decoração.
 */
export function Port({ id }: { id: string }) {
  return (
    <span
      aria-hidden="true"
      data-port={id}
      className="relative inline-block h-2 w-2 shrink-0 rounded-full border border-[#7A7970] bg-[#E8E7E1] transition-colors duration-200 motion-reduce:transition-none [&.is-lit]:border-[#2563EB] [&.is-lit]:bg-[#2563EB] [.is-lit_&]:border-[#2563EB] [.is-lit_&]:bg-[#2563EB]"
    />
  )
}

/** A linha do rótulo: porto + "01 · Por quê" (maiúsculas pelo CSS) + linha tracejada até a margem. */
export function LabelLine({ port, children }: { port: string; children: ReactNode }) {
  return (
    <div className="flex items-center gap-3">
      <Port id={port} />
      {/* O rótulo fica por cima do fio (o ramo do 09 passa por trás dele, sem riscar o texto). */}
      <p className={`${LABEL} relative z-[1] -mx-1.5 shrink-0 bg-[#E8E7E1] px-1.5`}>{children}</p>
      <span aria-hidden="true" className="h-px flex-1 border-t border-dashed border-[#C9C8C0]" />
    </div>
  )
}

export interface SectionHeaderProps {
  id: SectionId
  /** O H2, já com o nome trocado (`fill`). */
  title: string
  sub?: string
  /** H2 só para leitor de tela (01 Por quê). */
  titleHidden?: boolean
  /** `split`: H2 nas colunas 1–6 e sub nas 8–12 a partir de 1280 (padrão); `center`: centrado (09). */
  layout?: 'split' | 'center'
  /** Algo entre o rótulo e o H2 (o robô do 09). */
  before?: ReactNode
}

/**
 * O cabeçalho de seção do Antimetal ("05 · FAQ", seção 3): porto + rótulo mono + linha tracejada; depois o H2 em
 * Newsreader e o sub. O id do título é `<id>-titulo` (a seção usa `aria-labelledby`).
 */
export function SectionHeader({ id, title, sub, titleHidden = false, layout = 'split', before }: SectionHeaderProps) {
  const titleId = `${id}-titulo`
  if (titleHidden) {
    return (
      <div>
        <LabelLine port={id}>{sectionLabel(id)}</LabelLine>
        <h2 id={titleId} className="sr-only">
          {title}
        </h2>
      </div>
    )
  }
  if (layout === 'center') {
    return (
      <div>
        <LabelLine port={id}>{sectionLabel(id)}</LabelLine>
        <div className="mx-auto mt-10 flex max-w-[720px] flex-col items-center text-center md:mt-12">
          {before}
          <h2 id={titleId} className={`${H2} text-balance`}>
            {title}
          </h2>
          {sub ? <p className="mt-4 max-w-[52ch] text-[16px] leading-[1.6] text-[#5E5D56] md:text-[17px]">{sub}</p> : null}
        </div>
      </div>
    )
  }
  return (
    <div>
      <LabelLine port={id}>{sectionLabel(id)}</LabelLine>
      <div className="mt-8 grid gap-4 md:mt-10 xl:grid-cols-12 xl:gap-6">
        <h2 id={titleId} className={`${H2} text-balance xl:col-span-6`}>
          {title}
        </h2>
        {sub ? (
          <p className="max-w-[60ch] text-[16px] leading-[1.6] text-[#5E5D56] md:text-[17px] xl:col-span-5 xl:col-start-8 xl:pt-2 xl:font-serif xl:text-[20px] xl:leading-[1.4]">
            {sub}
          </p>
        ) : null}
      </div>
    </div>
  )
}
