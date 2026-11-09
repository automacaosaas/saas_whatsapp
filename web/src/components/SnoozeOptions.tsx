import { CalendarClock, Clock } from 'lucide-react'
import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { checkChoice, defaultChoice, inputValue, latestChoice, snoozeOptions } from '../lib/reminders'
import { useNow } from '../lib/useNow'

const option =
  'flex min-h-11 w-full items-center gap-3 rounded-2xl bg-white px-4 py-2.5 text-left text-sm font-medium ring-1 ring-slate-200 transition-colors duration-200 ease-mira hover:bg-mira-bg hover:ring-mira-blue/30 disabled:pointer-events-none disabled:text-slate-400'

interface Props {
  /** Enquanto o servidor guarda: os botões ficam desligados. */
  busy: boolean
  onPick: (until: string) => void
  /** Para quem lê a tela: de qual lembrete são estes horários. */
  label?: string
}

/**
 * Os horários do "Adiar", cada um com a hora exata ("Em 1 hora (10h15)", "Amanhã às 9h", "Segunda às 9h"), e
 * "Escolher…" com dia e horário de Brasília. Fica dentro do aviso ou da folha do lembrete (nunca uma folha sobre
 * outra). Quem usa guarda no servidor, que confere de novo que é no futuro.
 */
export function SnoozeOptions({ busy, onPick, label = 'Quando eu te lembro de novo' }: Props) {
  // As horas exatas continuam certas com as opções abertas por alguns minutos.
  const now = useNow(true, 30_000)
  const [choosing, setChoosing] = useState(false)
  const [value, setValue] = useState(() => defaultChoice(new Date()))
  const [problem, setProblem] = useState<string | null>(null)
  const formId = useId()
  const fieldId = useId()
  const hintId = useId()
  const problemId = useId()

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const checked = checkChoice(value, new Date())
    if ('error' in checked) {
      setProblem(checked.error)
      return
    }
    setProblem(null)
    onPick(checked.until)
  }

  return (
    <div>
      <ul aria-label={label} className="space-y-2">
        {snoozeOptions(now).map((o) => (
          <li key={o.id}>
            <button type="button" disabled={busy} onClick={() => onPick(o.until)} className={option}>
              <Clock size={16} aria-hidden="true" className="shrink-0 text-mira-blue" />
              {o.label}
            </button>
          </li>
        ))}
        <li>
          <button
            type="button"
            disabled={busy}
            aria-expanded={choosing}
            aria-controls={formId}
            onClick={() => setChoosing((c) => !c)}
            className={option}
          >
            <CalendarClock size={16} aria-hidden="true" className="shrink-0 text-mira-blue" />
            Escolher…
          </button>
        </li>
      </ul>
      {choosing && (
        <form id={formId} onSubmit={submit} noValidate className="mt-2 rounded-2xl bg-mira-bg p-3">
          <label htmlFor={fieldId} className="block text-sm font-medium">
            Dia e horário
          </label>
          <input
            id={fieldId}
            type="datetime-local"
            value={value}
            min={inputValue(now)}
            max={latestChoice(now)}
            onChange={(e) => {
              setValue(e.target.value)
              setProblem(null)
            }}
            aria-invalid={problem ? true : undefined}
            aria-describedby={problem ? `${hintId} ${problemId}` : hintId}
            className="mt-1.5 min-h-11 w-full rounded-xl border-0 bg-white px-3 text-base ring-1 ring-slate-300 focus:outline-none focus:ring-2 focus:ring-mira-blue"
          />
          <p id={hintId} className="mt-1 text-xs text-mira-muted">
            Horário de Brasília.
          </p>
          {problem && (
            <p id={problemId} role="alert" className="mt-1 text-sm text-red-700">
              {problem}
            </p>
          )}
          <button type="submit" disabled={busy} className="btn-primary mt-3 min-h-11 w-full px-5 text-sm">
            Adiar para esse horário
          </button>
        </form>
      )}
    </div>
  )
}
