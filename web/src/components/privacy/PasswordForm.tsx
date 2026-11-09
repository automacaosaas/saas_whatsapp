import { CircleCheck } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../../lib/api'
import { Alert } from '../ui'
import { PasswordField } from './PasswordField'

// Mesmo mínimo do cadastro e do servidor.
const MIN_LENGTH = 8

/** Trocar a senha. O servidor confere a atual e desconecta os outros aparelhos; este continua conectado. */
export function PasswordForm({ onChanged }: { onChanged: () => void }) {
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [repeat, setRepeat] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)

  const tooShort = next.length > 0 && next.length < MIN_LENGTH
  const mismatch = repeat.length > 0 && repeat !== next
  const valid = current.length > 0 && next.length >= MIN_LENGTH && repeat === next

  const edit = (set: (value: string) => void) => (value: string) => {
    set(value)
    setDone(false)
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!valid || busy) return
    setBusy(true)
    setError('')
    try {
      await api.changePassword(current, next)
      setCurrent('')
      setNext('')
      setRepeat('')
      setDone(true)
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} aria-label="Trocar senha" className="space-y-3">
      <p className="text-sm font-semibold">Trocar senha</p>
      <PasswordField label="Senha atual" value={current} onChange={edit(setCurrent)} autoComplete="current-password" disabled={busy} />
      <PasswordField
        label="Nova senha"
        value={next}
        onChange={edit(setNext)}
        autoComplete="new-password"
        disabled={busy}
        minLength={MIN_LENGTH}
        invalid={tooShort}
        hint={tooShort ? `A nova senha precisa ter pelo menos ${MIN_LENGTH} caracteres.` : undefined}
      />
      <PasswordField
        label="Repita a nova senha"
        value={repeat}
        onChange={edit(setRepeat)}
        autoComplete="new-password"
        disabled={busy}
        invalid={mismatch}
        hint={mismatch ? 'As duas senhas novas não são iguais.' : undefined}
      />
      {error && <Alert>{error}</Alert>}
      {done && (
        <p role="status" className="flex items-start gap-2 rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CircleCheck size={17} className="mt-0.5 shrink-0" aria-hidden="true" />
          Senha trocada! Desconectei os outros aparelhos; este continua conectado.
        </p>
      )}
      <button type="submit" disabled={!valid || busy} className="btn-primary min-h-11 px-5 text-sm">
        {busy ? 'Trocando…' : 'Trocar senha'}
      </button>
    </form>
  )
}
