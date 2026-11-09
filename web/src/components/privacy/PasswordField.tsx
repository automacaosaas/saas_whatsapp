import { Circle, CircleCheck, Eye, EyeOff } from 'lucide-react'
import { motion } from 'motion/react'
import { useId, useState } from 'react'
import type { Ref } from 'react'
import { EASE } from '../../lib/motion'

interface Props {
  label: string
  value: string
  onChange: (value: string) => void
  autoComplete: 'current-password' | 'new-password'
  /**
   * Tamanho mínimo, conferido enquanto a pessoa digita: a regra fica embaixo do campo e fica verde, com check, quando a
   * senha chega lá. É o motivo visível de um botão que ainda está desligado.
   */
  minLength?: number
  /** Mensagem embaixo do campo. Com `invalid`, ela fica vermelha, marca o campo e aparece no lugar da regra. */
  hint?: string
  invalid?: boolean
  disabled?: boolean
  inputRef?: Ref<HTMLInputElement>
}

/** Campo de senha com o olho para conferir o que foi digitado (no celular, digitar escondido engana fácil). */
export function PasswordField({ label, value, onChange, autoComplete, minLength, hint, invalid, disabled, inputRef }: Props) {
  const id = useId()
  const [shown, setShown] = useState(false)
  // Embaixo do campo vai uma coisa só: o erro, a regra do tamanho ou a dica, nessa ordem.
  const error = invalid ? hint : undefined
  const rule = error ? undefined : minLength
  const note = error ?? (rule === undefined ? hint : undefined)
  const noteId = `${id}-note`
  const described = Boolean(note) || rule !== undefined

  return (
    <div>
      <label id={`${id}-label`} htmlFor={id} className="text-sm font-medium text-slate-700">
        {label}
      </label>
      <div className="relative mt-1">
        <input
          ref={inputRef}
          id={id}
          type={shown ? 'text' : 'password'}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete}
          // Com a senha à mostra, o teclado do celular não pode pôr maiúscula nem "corrigir" o que foi digitado.
          autoCapitalize="none"
          autoCorrect="off"
          spellCheck={false}
          maxLength={200}
          disabled={disabled}
          aria-invalid={invalid || undefined}
          aria-describedby={described ? noteId : undefined}
          className={`block min-h-11 w-full rounded-xl bg-slate-50 pl-3.5 pr-12 text-[16px] ring-1 transition focus:bg-white focus:outline-none focus:ring-2 disabled:opacity-60 ${
            invalid ? 'ring-red-300 focus:ring-red-500' : 'ring-slate-200 focus:ring-mira-blue'
          }`}
        />
        <button
          type="button"
          onClick={() => setShown((s) => !s)}
          // O toque não tira o foco do campo: no celular, o teclado continua aberto.
          onMouseDown={(e) => e.preventDefault()}
          disabled={disabled}
          aria-label="Mostrar senha"
          aria-pressed={shown}
          aria-controls={id}
          // Com mais de uma senha na tela (trocar senha), cada olho diz de qual campo é.
          aria-describedby={`${id}-label`}
          className="absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-xl text-slate-500 transition hover:text-mira-ink focus-visible:[outline-offset:-2px] disabled:opacity-60"
        >
          {shown ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
        </button>
      </div>
      {rule !== undefined ? (
        <LengthRule id={noteId} min={rule} met={value.length >= rule} />
      ) : (
        note && (
          <span id={noteId} className={`mt-1.5 block text-[13px] leading-5 ${error ? 'text-red-600' : 'text-mira-muted'}`}>
            {note}
          </span>
        )
      )}
    </div>
  )
}

/**
 * A regra do tamanho: cinza com um círculo vazio enquanto falta, verde com check quando chega lá. Quem usa leitor de
 * tela ouve a mudança uma vez (pronto / ainda não), e não a cada letra.
 */
function LengthRule({ id, min, met }: { id: string; min: number; met: boolean }) {
  return (
    <p
      id={id}
      aria-live="polite"
      aria-atomic="true"
      className={`mt-1.5 flex items-center gap-1.5 text-[13px] font-medium leading-5 transition-colors duration-200 ${
        met ? 'text-emerald-700' : 'text-mira-muted'
      }`}
    >
      <motion.span
        aria-hidden="true"
        className="inline-flex"
        initial={false}
        animate={met ? { scale: [0.5, 1.2, 1] } : { scale: 1 }}
        transition={{ duration: 0.3, ease: EASE }}
      >
        {met ? <CircleCheck size={15} strokeWidth={2.4} /> : <Circle size={15} />}
      </motion.span>
      {`Pelo menos ${min} caracteres`}
      <span className="sr-only">{met ? ': pronto' : ': ainda não'}</span>
    </p>
  )
}
