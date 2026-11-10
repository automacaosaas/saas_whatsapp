import { ArrowDownRight } from 'lucide-react'
import { LazyMotion, MotionConfig, domAnimation, m, useReducedMotion } from 'motion/react'
import type { ReactNode } from 'react'
import { EASE } from '../../lib/motion'
import { fill } from '../brand'
import { Port } from '../sections/kit/SectionHeader'
import { BODY, CHIP, H3_SERIF, LABEL } from '../sections/kit/tw'
import { CHAPTERS } from './chapterData'
import type { Chapter } from './chapterData'
import { useReveal } from './useReveal'

/**
 * Os cinco capítulos do 03 · Como funciona (docs/MIRA_SITE.md, seção 4.5), todos na clínica da Paula (exemplo): a
 * mesma empresa ficando mais conhecida a cada capítulo. Cada um: porto do fio, rótulo, título, texto, selo ou ficha de
 * prova, e a cena na moldura do app. É a ilha `comoFunciona` (anexo A.1.2): sem props, com os próprios provedores.
 */

function ChapterText({ chapter, reduced, children }: { chapter: Chapter; reduced: boolean; children?: ReactNode }) {
  const reveal = useReveal<HTMLDivElement>(reduced)
  const titleId = `capitulo-${chapter.id}-titulo`
  return (
    <m.div
      ref={reveal.ref}
      initial={false}
      animate={reveal.animate}
      transition={{ duration: 0.35, ease: EASE }}
      className="lg:col-span-5 lg:self-center"
    >
      <div className="flex items-center gap-3">
        <Port id={`como-funciona-${chapter.id}`} />
        <p className={LABEL}>{`${chapter.n} · ${chapter.label}`}</p>
      </div>
      <h3 id={titleId} className={`${H3_SERIF} mt-4 max-w-[20ch] text-balance`}>
        {fill(chapter.title)}
      </h3>
      <p className={`${BODY} mt-4 max-w-[40ch]`}>{fill(chapter.text)}</p>
      {chapter.proof ? (
        <a
          href={chapter.proof.href}
          className={`mt-5 inline-flex min-h-11 items-center gap-2 rounded-full border border-dashed border-[#7A7970] px-3.5 font-mono text-[12px] leading-tight text-[#26282E] transition-colors hover:border-[#1D4ED8] hover:text-[#1D4ED8]`}
        >
          {chapter.proof.label}
          <ArrowDownRight size={14} aria-hidden="true" />
        </a>
      ) : null}
      {chapter.badge ? <p className={`${CHIP.label} mt-5`}>{chapter.badge}</p> : null}
      {children}
    </m.div>
  )
}

export function ChapterList() {
  const reduced = Boolean(useReducedMotion())
  return (
    <ol className="space-y-16 md:space-y-20 xl:space-y-24">
      {CHAPTERS.map((chapter) => (
        <li
          key={chapter.id}
          aria-labelledby={`capitulo-${chapter.id}-titulo`}
          className="grid gap-6 lg:grid-cols-12 lg:items-center lg:gap-6"
        >
          <ChapterText chapter={chapter} reduced={reduced} />
          <div className="mx-auto w-full max-w-[704px] lg:col-span-7 lg:max-w-[640px] lg:justify-self-end">
            <chapter.Scene />
          </div>
        </li>
      ))}
    </ol>
  )
}

/** A ilha do 03: os cinco capítulos, com os provedores de movimento próprios. */
export function Chapters() {
  return (
    <MotionConfig reducedMotion="user">
      <LazyMotion features={domAnimation}>
        <ChapterList />
      </LazyMotion>
    </MotionConfig>
  )
}
