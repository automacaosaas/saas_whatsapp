import { ArrowRight } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Logo } from '../components/ui'
import { APP_NAME } from '../config'
import { useStore } from '../lib/store'

export function Auth() {
  const { signUp, logIn } = useStore()
  const [mode, setMode] = useState<'signup' | 'login'>('signup')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [company, setCompany] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setSending(true)
    try {
      if (mode === 'signup') {
        await signUp({ name: name.trim(), email: email.trim(), password, company: company.trim() })
      } else {
        await logIn({ email: email.trim(), password })
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
      setSending(false)
    }
  }

  const minPassword = mode === 'signup' ? 8 : 1
  const valid =
    email.includes('@') && password.length >= minPassword && (mode === 'login' || (name.trim() && company.trim()))

  return (
    <div className="hero-gradient flex min-h-full flex-col items-center px-4 py-8">
      <Logo size={32} />

      <div className="mt-12 w-full max-w-md text-center sm:mt-16">
        <h1 className="text-[32px] font-semibold leading-tight tracking-tight sm:text-[38px]">
          Deixe o agente cuidar
          <br />
          da sua empresa
        </h1>
        <p className="mt-3 text-[15px] text-neutral-700">
          Conecte WhatsApp, Google Maps e seu site. O {APP_NAME} aprende como sua empresa funciona e trabalha por você.
        </p>
      </div>

      <form onSubmit={submit} className="mt-8 w-full max-w-md rounded-[28px] bg-white p-6 shadow-float ring-1 ring-black/5">
        <div className="mb-5 flex rounded-full bg-neutral-100 p-1">
          {(['signup', 'login'] as const).map((m) => (
            <button
              key={m}
              type="button"
              onClick={() => {
                setMode(m)
                setError('')
              }}
              className={`flex-1 rounded-full py-2 text-sm font-medium transition ${
                mode === m ? 'bg-white shadow-sm' : 'text-neutral-500'
              }`}
            >
              {m === 'signup' ? 'Criar conta' : 'Entrar'}
            </button>
          ))}
        </div>

        <div className="space-y-3">
          {mode === 'signup' && (
            <>
              <Field label="Seu nome" value={name} onChange={setName} autoComplete="name" />
              <Field label="Nome da empresa" value={company} onChange={setCompany} autoComplete="organization" />
            </>
          )}
          <Field label="E-mail" type="email" value={email} onChange={setEmail} autoComplete="email" />
          <Field
            label="Senha"
            type="password"
            value={password}
            onChange={setPassword}
            autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
            hint={mode === 'signup' ? 'Mínimo de 8 caracteres' : undefined}
          />
        </div>

        {error && (
          <p role="alert" className="mt-4 rounded-xl bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={!valid || sending}
          className="mt-5 flex w-full items-center justify-center gap-2 rounded-full bg-neutral-900 py-3 text-sm font-medium text-white transition disabled:bg-neutral-200 disabled:text-neutral-400"
        >
          {sending ? 'Um instante…' : mode === 'signup' ? 'Criar conta grátis' : 'Entrar'}
          <ArrowRight size={16} />
        </button>
        <p className="mt-3 text-center text-xs text-neutral-400">Sem cartão de crédito no plano grátis.</p>
      </form>
    </div>
  )
}

interface FieldProps {
  label: string
  value: string
  onChange: (v: string) => void
  type?: string
  autoComplete?: string
  hint?: string
}

function Field({ label, value, onChange, type = 'text', autoComplete, hint }: FieldProps) {
  return (
    <label className="block text-left">
      <span className="text-sm font-medium text-neutral-700">{label}</span>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete}
        className="mt-1 w-full rounded-xl bg-neutral-50 px-3.5 py-2.5 text-[15px] ring-1 ring-black/10 transition focus:bg-white focus:outline-none focus:ring-2 focus:ring-neutral-900"
      />
      {hint && <span className="mt-1 block text-xs text-neutral-400">{hint}</span>}
    </label>
  )
}
