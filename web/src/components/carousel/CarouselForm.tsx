import { Sparkles } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { goals, SLIDES_DEFAULT, SLIDES_MAX, SLIDES_MIN, TOPIC_MAX, TOPIC_MIN } from '../../lib/carousel'
import type { CarouselGoal, CarouselRequest } from '../../lib/types'
import { formatCount, formatResetDay } from '../../lib/usage'
import type { PremiumAllowance } from '../../lib/usage'
import { Choices, Stepper } from './Controls'

// O contador de letras só aparece quando falta pouco para o limite.
const COUNT_FROM = TOPIC_MAX - 50

interface Props {
  busy: boolean
  onSubmit: (request: CarouselRequest) => void
  /**
   * O "Capricho máximo" (Studio): sem a prop, o seletor não aparece; `null`, aparece enquanto a franquia ainda não
   * chegou (o servidor confere de qualquer jeito); acabou no mês, fica desligado com a data em que volta.
   */
  premium?: PremiumAllowance | null
}

/**
 * O pedido do carrossel: o tema numa caixa só e o objetivo à vista. O número de lâminas já vem com o padrão e muda num
 * toque; o estilo se escolhe depois, no editor, com as lâminas prontas (o carrossel nasce no estilo Luar).
 */
export function CarouselForm({ busy, onSubmit, premium }: Props) {
  const topicId = useId()
  const [topic, setTopic] = useState('')
  const [goal, setGoal] = useState<CarouselGoal>('teach')
  const [slides, setSlides] = useState(SLIDES_DEFAULT)
  const [pickSlides, setPickSlides] = useState(false)
  const [touched, setTouched] = useState(false)
  const [best, setBest] = useState(false)
  const stepper = useRef<HTMLDivElement>(null)
  const short = topic.trim().length < TOPIC_MIN
  const invalid = touched && short
  const exhausted = premium?.exhausted ?? false
  const wantsBest = best && !exhausted

  // Quem abriu o seletor de lâminas continua nele (o link que tocou deu lugar ao seletor).
  useEffect(() => {
    if (pickSlides) stepper.current?.querySelector<HTMLButtonElement>('button:not(:disabled)')?.focus()
  }, [pickSlides])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    setTouched(true)
    if (short || busy) return
    // O pedido comum vai como sempre; só o capricho máximo leva o campo a mais.
    onSubmit({ topic: topic.trim(), goal, slides, style: 'mira', ...(wantsBest ? { premium: true } : {}) })
  }

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-6">
      <div>
        <label htmlFor={topicId} className="text-sm font-semibold">
          Sobre o que é o carrossel?
        </label>
        {/* A mesma cara da caixa de mensagem do Início: pedir um carrossel é como pedir qualquer coisa para a Luvela. */}
        <div
          className={`mt-2 rounded-[28px] bg-white p-3 shadow-float ring-1 transition-shadow duration-200 focus-within:ring-2 focus-within:ring-mira-blue ${
            invalid ? 'ring-red-300' : 'ring-black/5'
          }`}
        >
          <textarea
            id={topicId}
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            onBlur={() => setTouched(true)}
            maxLength={TOPIC_MAX}
            rows={3}
            disabled={busy}
            placeholder="Ex.: 5 dicas para cuidar do sorriso"
            aria-describedby={`${topicId}-hint`}
            aria-invalid={invalid}
            className="block w-full resize-none bg-transparent px-2 py-1 text-[16px] leading-relaxed text-mira-ink placeholder:text-slate-500 focus:outline-none disabled:opacity-60"
          />
        </div>
        <p id={`${topicId}-hint`} className={`mt-2 flex justify-between gap-3 px-1 text-xs ${invalid ? 'text-red-700' : 'text-mira-muted'}`}>
          <span>{invalid ? `Escreva um tema com pelo menos ${TOPIC_MIN} letras.` : 'Eu uso o que já sei da sua empresa.'}</span>
          {topic.length >= COUNT_FROM && (
            <span className="shrink-0 tabular-nums">
              {topic.length}/{TOPIC_MAX}
            </span>
          )}
        </p>
      </div>

      <Choices legend="Objetivo" variant="segmented" options={goals} value={goal} onChange={setGoal} disabled={busy} />

      {premium !== undefined && (
        <PremiumChoice allowance={premium} checked={wantsBest} onChange={setBest} disabled={busy} />
      )}

      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-3">
        {pickSlides ? (
          <div ref={stepper}>
            <Stepper label="Lâminas" value={slides} min={SLIDES_MIN} max={SLIDES_MAX} onChange={setSlides} disabled={busy} />
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setPickSlides(true)}
            disabled={busy}
            aria-label={`${slides} lâminas, mudar`}
            className="-ml-1 inline-flex min-h-11 items-center gap-1.5 rounded-full px-1 text-sm text-mira-muted transition-colors hover:text-mira-ink disabled:opacity-60"
          >
            {slides} lâminas
            <span aria-hidden="true">·</span>
            <span className="font-semibold text-mira-blue">mudar</span>
          </button>
        )}
        <button type="submit" disabled={busy || short} className="btn-primary min-h-12 px-6 text-[15px]">
          <Sparkles size={17} aria-hidden="true" />
          {busy ? 'Criando…' : 'Criar carrossel'}
        </button>
      </div>
    </form>
  )
}

interface PremiumChoiceProps {
  allowance: PremiumAllowance | null
  checked: boolean
  onChange: (checked: boolean) => void
  disabled: boolean
}

/** "Capricho máximo": uma escolha só, desligada por padrão. O limite do mês só vira aviso quando acaba. */
function PremiumChoice({ allowance, checked, onChange, disabled }: PremiumChoiceProps) {
  const titleId = useId()
  const hintId = useId()
  const exhausted = allowance?.exhausted ?? false
  const limit = allowance?.limit ?? null
  const hint =
    exhausted && allowance
      ? `Você já usou os ${formatCount(limit ?? 0)} deste mês. Volta em ${formatResetDay(allowance.resetsOn)}.`
      : `Eu uso a IA mais capaz para caprichar ainda mais.${limit ? ` Até ${formatCount(limit)} por mês.` : ''}`

  // A linha inteira é o alvo do toque (44 px); o nome é só o título, e a explicação vai como descrição.
  return (
    <label
      className={`-mx-1 flex min-h-11 items-start gap-3 rounded-2xl px-1 py-1.5 has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-mira-blue ${
        exhausted || disabled ? 'cursor-not-allowed' : 'cursor-pointer'
      }`}
    >
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        disabled={disabled || exhausted}
        aria-labelledby={titleId}
        aria-describedby={hintId}
        className="mt-0.5 h-5 w-5 shrink-0 accent-mira-ink disabled:opacity-60"
      />
      <span className="min-w-0">
        <span id={titleId} className={`block text-sm font-semibold ${exhausted ? 'text-mira-muted' : ''}`}>
          Capricho máximo
        </span>
        <span id={hintId} className="mt-0.5 block text-xs text-mira-muted">
          {hint}
        </span>
      </span>
    </label>
  )
}
