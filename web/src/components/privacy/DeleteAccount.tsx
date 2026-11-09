import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useStore } from '../../lib/store'
import { Confirm } from '../Confirm'
import { Alert } from '../ui'
import { PasswordField } from './PasswordField'

/** Apagar a conta: pede a senha, confirma e só então apaga. Depois disso o app volta para a tela de entrar. */
export function DeleteAccount() {
  const { me, deleteAccount } = useStore()
  const [password, setPassword] = useState('')
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const ask = (e: FormEvent) => {
    e.preventDefault()
    if (!password) return
    setError('')
    setConfirming(true)
  }

  const erase = async () => {
    setBusy(true)
    try {
      await deleteAccount(password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
      setConfirming(false)
      setBusy(false)
    }
  }

  return (
    <>
      <form onSubmit={ask} aria-label="Apagar conta" className="space-y-3">
        <p className="text-sm leading-relaxed text-slate-600">
          Apaga sua conta e os dados da empresa aqui: Cérebro, conexões, rotinas, conversas comigo, carrosséis, avisos e
          histórico. Não dá para desfazer. Se quiser guardar uma cópia, baixe seus dados antes.
        </p>
        <PasswordField
          label="Sua senha, para confirmar"
          value={password}
          onChange={setPassword}
          autoComplete="current-password"
          disabled={busy}
        />
        {error && <Alert>{error}</Alert>}
        <button type="submit" disabled={!password || busy} className="btn-danger min-h-11 px-5 text-sm">
          <Trash2 size={16} /> Apagar minha conta
        </button>
      </form>

      <Confirm
        open={confirming}
        title="Apagar a conta de vez?"
        confirmLabel="Sim, apagar tudo"
        busyLabel="Apagando…"
        busy={busy}
        danger
        onConfirm={() => void erase()}
        onClose={() => setConfirming(false)}
      >
        A conta e os dados da {me?.company.name ?? 'sua empresa'} serão apagados agora, e você sai em seguida.
      </Confirm>
    </>
  )
}
