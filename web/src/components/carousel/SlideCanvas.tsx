import { ArrowRight, Check } from 'lucide-react'
import type { Ref } from 'react'
import { BODY_MAX, BULLET_MAX, HEADLINE_MAX } from '../../lib/carousel'
import type { CarouselStyle, Slide, SlideKind } from '../../lib/types'
import { EditableText } from './EditableText'

/** Tamanho real da lâmina do Instagram (4:5). Na tela ela aparece reduzida; no PNG, exatamente assim. */
export const SLIDE_W = 1080
export const SLIDE_H = 1350

interface Theme {
  background: string
  text: string
  muted: string
  accent: string
  ring: string
  mark: string
  bullet: string
  cta: string
}

// Mira: degradê azul → verde. Claro: branco com toques azul e verde. Noite: azul-marinho com brilhos.
// No Mira, os tons são os mais fundos da marca: o texto branco fica legível em toda a lâmina (5,4:1 ou mais), e o
// brilho verde-limão do canto, onde fica o título da capa, é bem leve.
const themes: Record<CarouselStyle, Theme> = {
  mira: {
    background:
      'radial-gradient(circle at 88% 6%, rgba(56,189,248,.6), rgba(56,189,248,0) 42%), radial-gradient(circle at 4% 98%, rgba(163,230,53,.15), rgba(163,230,53,0) 40%), linear-gradient(155deg, #1D4ED8 0%, #0F766E 62%, #047857 100%)',
    text: 'text-white',
    muted: 'text-white/90',
    accent: 'text-white',
    ring: 'border-white/25',
    mark: 'bg-white text-blue-700',
    bullet: 'bg-white text-teal-700',
    cta: 'bg-white text-mira-ink',
  },
  light: {
    background:
      'radial-gradient(circle at 100% 0%, rgba(56,189,248,.22), rgba(56,189,248,0) 40%), radial-gradient(circle at 0% 100%, rgba(16,185,129,.18), rgba(16,185,129,0) 42%), #FFFFFF',
    text: 'text-mira-ink',
    muted: 'text-mira-muted',
    accent: 'text-mira-blue',
    ring: 'border-mira-blue/15',
    mark: 'brand-gradient text-white',
    bullet: 'brand-gradient text-white',
    cta: 'brand-gradient text-white',
  },
  night: {
    background:
      'radial-gradient(circle at 92% 4%, rgba(37,99,235,.6), rgba(37,99,235,0) 44%), radial-gradient(circle at 2% 100%, rgba(16,185,129,.45), rgba(16,185,129,0) 44%), #0B1530',
    text: 'text-white',
    muted: 'text-slate-300',
    accent: 'text-mira-sky [text-shadow:0_0_48px_rgba(56,189,248,.65)]',
    ring: 'border-mira-sky/25',
    mark: 'brand-gradient text-white',
    bullet: 'bg-mira-green/15 text-mira-green ring-2 ring-mira-green/60',
    cta: 'brand-gradient text-white shadow-[0_0_90px_rgba(16,185,129,.55)]',
  },
}

/** Frase curta fica grande; frase longa diminui um degrau, sempre cabendo na lâmina. */
const fit = (text: string, steps: [number, number][], smallest: number) =>
  steps.find(([chars]) => text.length <= chars)?.[1] ?? smallest

const headlineSize: Record<SlideKind, (text: string) => number> = {
  cover: (t) => fit(t, [[28, 112], [56, 94], [90, 78]], 66),
  content: (t) => fit(t, [[40, 80], [80, 68]], 58),
  list: (t) => fit(t, [[40, 72], [80, 62]], 54),
  quote: (t) => fit(t, [[60, 72], [100, 62]], 54),
  cta: (t) => fit(t, [[35, 96], [70, 80]], 66),
}
const bodySize = (t: string) => fit(t, [[140, 44], [260, 38]], 34)
const bulletSize = (items: string[]) => fit(items.join(''), [[200, 42], [400, 36]], 30)

interface Props {
  slide: Slide
  index: number
  total: number
  style: CarouselStyle
  company: string
  /** Edição no lugar: recebe a lâmina alterada. Sem isso, a lâmina é só para ver e exportar. */
  onChange?: (slide: Slide) => void
  ref?: Ref<HTMLDivElement>
}

/** Uma lâmina em tamanho real, no modelo do tipo (capa, texto, lista, citação, chamada) e do estilo escolhido. */
export function SlideCanvas({ slide, index, total, style, company, onChange, ref }: Props) {
  const t = themes[style]
  const n = index + 1
  const set = onChange && ((patch: Partial<Slide>) => onChange({ ...slide, ...patch }))
  // Item em branco só existe durante a edição; na imagem ele não aparece (o servidor também o descarta).
  const items = slide.bullets.map((text, i) => ({ text, i })).filter(({ text }) => set || text.trim())

  const headline = (className: string) => (
    <EditableText
      as="h2"
      value={slide.headline}
      onChange={set && ((headline) => set({ headline }))}
      required
      maxLength={HEADLINE_MAX}
      label={`Título da lâmina ${n}`}
      className={className}
      style={{ fontSize: headlineSize[slide.kind](slide.headline) }}
    />
  )

  const body = (className: string) => (
    <EditableText
      value={slide.body}
      onChange={set && ((body) => set({ body }))}
      maxLength={BODY_MAX}
      label={`Texto da lâmina ${n}`}
      placeholder="Toque para escrever um texto"
      className={`${t.muted} ${className}`}
      style={{ fontSize: bodySize(slide.body) }}
    />
  )

  const emoji = (className: string) => slide.emoji && <span className={`block leading-none ${className}`}>{slide.emoji}</span>

  return (
    <div
      ref={ref}
      className={`relative flex flex-col overflow-hidden p-24 font-sans ${t.text}`}
      style={{ width: SLIDE_W, height: SLIDE_H, background: t.background }}
    >
      {/* Dois anéis no canto, o "olhar" da marca. */}
      <span className={`pointer-events-none absolute -right-48 -top-48 h-[620px] w-[620px] rounded-full border-[6px] ${t.ring}`} />
      <span className={`pointer-events-none absolute -right-16 -top-16 h-[340px] w-[340px] rounded-full border-[6px] ${t.ring}`} />

      <div className="relative flex min-h-0 flex-1 flex-col">
        {slide.kind === 'cover' && (
          <>
            {emoji('text-[128px]')}
            <div className="mt-auto">
              {headline('font-extrabold leading-[1.02] tracking-[-0.035em]')}
              {body('mt-10 leading-[1.35]')}
            </div>
          </>
        )}

        {slide.kind === 'content' && (
          <div className="my-auto">
            <div className="flex items-center gap-8">
              <span className={`text-[132px] font-extrabold leading-none tracking-[-0.04em] ${t.accent}`}>
                {String(n).padStart(2, '0')}
              </span>
              {emoji('text-[96px]')}
            </div>
            {headline('mt-10 font-bold leading-[1.06] tracking-[-0.03em]')}
            {body('mt-8 leading-[1.4]')}
          </div>
        )}

        {slide.kind === 'list' && (
          <div className="my-auto">
            {emoji('mb-8 text-[96px]')}
            {headline('font-bold leading-[1.08] tracking-[-0.03em]')}
            {items.length > 0 && (
              <ul className="mt-14 space-y-8">
                {items.map(({ text: item, i }) => (
                  <li key={i} className="flex items-start gap-7">
                    <span className={`mt-1 flex h-[60px] w-[60px] shrink-0 items-center justify-center rounded-full ${t.bullet}`}>
                      <Check size={34} strokeWidth={3} />
                    </span>
                    <EditableText
                      as="span"
                      value={item}
                      onChange={set && ((text) => set({ bullets: slide.bullets.map((b, j) => (j === i ? text : b)) }))}
                      onDone={(text) => {
                        if (!text.trim()) set?.({ bullets: slide.bullets.filter((_, j) => j !== i) })
                      }}
                      maxLength={BULLET_MAX}
                      label={`Item ${i + 1} da lâmina ${n}`}
                      className="block min-w-0 flex-1 font-semibold leading-[1.3]"
                      style={{ fontSize: bulletSize(slide.bullets) }}
                    />
                  </li>
                ))}
              </ul>
            )}
            {body('mt-10 leading-[1.4]')}
          </div>
        )}

        {slide.kind === 'quote' && (
          <div className="my-auto">
            <span aria-hidden="true" className={`block text-[260px] font-extrabold leading-[0.6] ${t.accent}`}>
              “
            </span>
            {headline('mt-6 font-semibold leading-[1.18] tracking-[-0.02em]')}
            {(slide.body || set) && (
              <div className={`mt-12 flex gap-4 text-[38px] font-medium ${t.muted}`}>
                <span aria-hidden="true">—</span>
                <EditableText
                  as="span"
                  value={slide.body}
                  onChange={set && ((text) => set({ body: text }))}
                  maxLength={BODY_MAX}
                  label={`Autor da citação da lâmina ${n}`}
                  placeholder="Quem disse"
                  className="block min-w-0 flex-1"
                />
              </div>
            )}
          </div>
        )}

        {slide.kind === 'cta' && (
          <div className="my-auto">
            {emoji('text-[128px]')}
            {headline('mt-10 font-extrabold leading-[1.04] tracking-[-0.035em]')}
            {body('mt-8 leading-[1.4]')}
            <span className={`mt-16 flex h-[132px] w-[132px] items-center justify-center rounded-full ${t.cta}`}>
              <ArrowRight size={64} strokeWidth={2.6} />
            </span>
          </div>
        )}
      </div>

      <footer className="relative mt-12 flex items-center justify-between gap-8 text-[30px] font-semibold">
        <span className="flex min-w-0 items-center gap-5">
          <span className={`flex h-16 w-16 shrink-0 items-center justify-center rounded-[20px] text-[30px] font-bold ${t.mark}`}>
            {company.trim()[0]?.toUpperCase() ?? 'M'}
          </span>
          <span className="truncate">{company}</span>
        </span>
        <span className={`shrink-0 tabular-nums ${t.muted}`}>
          {n}/{total}
        </span>
      </footer>
    </div>
  )
}
