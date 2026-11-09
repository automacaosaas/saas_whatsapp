import { Minus, Plus } from 'lucide-react'
import { motion } from 'motion/react'
import { useId } from 'react'

interface Option<T extends string> {
  id: T
  label: string
  /** Bolinha de cor ao lado do nome (estilos). */
  swatch?: string
}

interface ChoicesProps<T extends string> {
  legend: string
  options: Option<T>[]
  value: T
  onChange: (value: T) => void
  /** "segmented": uma pílula com o destaque deslizando; "chips": botões soltos. */
  variant?: 'segmented' | 'chips'
  disabled?: boolean
}

/** Escolha de uma opção (rádios por baixo: setas do teclado e leitores de tela funcionam como esperado). */
export function Choices<T extends string>({ legend, options, value, onChange, variant = 'chips', disabled }: ChoicesProps<T>) {
  const name = useId()
  const segmented = variant === 'segmented'

  return (
    <fieldset disabled={disabled} className="min-w-0">
      <legend className="text-sm font-semibold">{legend}</legend>
      <div className={segmented ? 'mt-2 flex w-full rounded-full bg-mira-bg p-1 ring-1 ring-black/5' : 'mt-2 flex flex-wrap gap-2'}>
        {options.map((o) => {
          const active = o.id === value
          return (
            <label
              key={o.id}
              className={`relative flex min-h-11 cursor-pointer items-center justify-center gap-2 rounded-full px-4 text-sm font-medium transition has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-mira-blue ${
                segmented
                  ? `flex-1 ${active ? 'text-mira-ink' : 'text-mira-muted hover:text-mira-ink'}`
                  : active
                    ? 'bg-mira-ink text-white'
                    : 'bg-white text-slate-700 ring-1 ring-slate-200 hover:ring-mira-blue/40'
              }`}
            >
              <input
                type="radio"
                name={name}
                value={o.id}
                checked={active}
                onChange={() => onChange(o.id)}
                className="sr-only"
              />
              {segmented && active && (
                <motion.span layoutId={`${name}-pill`} className="absolute inset-0 rounded-full bg-white shadow-soft ring-1 ring-black/5" />
              )}
              {o.swatch && <span aria-hidden="true" className={`relative h-4 w-4 shrink-0 rounded-full ${o.swatch}`} />}
              <span className="relative">{o.label}</span>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

interface StepperProps {
  label: string
  value: number
  min: number
  max: number
  onChange: (value: number) => void
  disabled?: boolean
}

export function Stepper({ label, value, min, max, onChange, disabled }: StepperProps) {
  const id = useId()
  const button =
    'flex h-11 w-11 items-center justify-center rounded-full text-mira-ink transition-colors hover:bg-mira-bg disabled:text-slate-300 disabled:hover:bg-transparent'

  return (
    <div>
      <span id={id} className="text-sm font-semibold">
        {label}
      </span>
      <div role="group" aria-labelledby={id} className="mt-2 flex w-fit items-center gap-1 rounded-full bg-white p-1 ring-1 ring-slate-200">
        <button
          type="button"
          aria-label={`Menos ${label.toLowerCase()}`}
          disabled={disabled || value <= min}
          onClick={() => onChange(value - 1)}
          className={button}
        >
          <Minus size={18} />
        </button>
        <output aria-live="polite" className="w-10 text-center text-lg font-semibold tabular-nums">
          {value}
        </output>
        <button
          type="button"
          aria-label={`Mais ${label.toLowerCase()}`}
          disabled={disabled || value >= max}
          onClick={() => onChange(value + 1)}
          className={button}
        >
          <Plus size={18} />
        </button>
      </div>
    </div>
  )
}
