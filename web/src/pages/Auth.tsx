import { ArrowLeft, ArrowRight, Download, History, ShieldCheck } from 'lucide-react'
import { motion } from 'motion/react'
import { useId, useRef, useState } from 'react'
import type { FormEvent, Ref } from 'react'
import { flushSync } from 'react-dom'
import { Logo } from '../components/Logo'
import { PasswordField } from '../components/privacy/PasswordField'
import { Sheet } from '../components/Sheet'
import { Alert } from '../components/ui'
import { EASE } from '../lib/motion'
import type { AuthMode } from '../lib/siteHandoff'
import { useStore } from '../lib/store'
import { peekPendingPrompt } from '../site/handoff'

// O mesmo que o servidor confere no cadastro (SignupIn): senha de 8 caracteres ou mais, e-mail com "@" e ponto.
const MIN_PASSWORD = 8
const EMAIL_FORMAT = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

const EMAIL_HINT = 'Confira o e-mail. Ele fica assim: nome@empresa.com.br'
const LINK_HINT = 'Confira o link (por exemplo, suaempresa.com.br) ou deixe em branco.'

/** O básico do que o servidor aceita como link: um endereço com ponto e sem espaço. O "https://" ele mesmo completa. */
function looksLikeLink(value: string) {
  if (/\s/.test(value)) return false
  try {
    const url = new URL(/^https?:\/\//i.test(value) ? value : `https://${value}`)
    return url.hostname.includes('.') && !url.username && !url.password
  } catch {
    return false
  }
}

// Só o que o código já faz (docs/MIRA_PRODUCT.md §8). Anotar e lembrar o que o dono disse são do nível "Agir sozinha"
// (N3): saem na hora, com recibo e "Desfazer" na conversa. Apagar, dado de pagamento, o que não saiu das palavras dele e
// rotina nova são N2: só entram com o ok do dono. O aceite dos Termos entra quando o texto deles for aprovado.
const PROMISES = [
  {
    icon: ShieldCheck,
    text: 'O que você me conta eu anoto e lembro na hora, com recibo e Desfazer. Apagar, dado de pagamento e rotina nova só com o seu ok.',
  },
  { icon: History, text: 'As ações importantes ficam no Histórico: o que foi feito, por quem e quando.' },
  { icon: Download, text: 'Em Privacidade e segurança, você baixa uma cópia dos seus dados ou apaga a conta quando quiser.' },
]

type Mode = AuthMode
/** Tela do cadastro (1: a conta; 2: a empresa) e o lado de onde ela entra (0: sem animar, como na primeira vez). */
type Step = { screen: 1 | 2; from: -1 | 0 | 1 }

/** O pedido escrito no site aparece inteiro até este tamanho; o resto vira "…" (ele vai inteiro para a conversa). */
const PENDING_PREVIEW_CHARS = 140

function preview(text: string): string {
  const chars = Array.from(text.replace(/\s+/g, ' ').trim())
  return chars.length > PENDING_PREVIEW_CHARS ? `${chars.slice(0, PENDING_PREVIEW_CHARS - 1).join('').trimEnd()}…` : chars.join('')
}

export interface AuthProps {
  /** O modo pelo endereço (/criar-conta, /entrar); sem ele, "Criar conta" (ou "Entrar" se a sessão acabou). */
  initialMode?: Mode
  /** A pessoa trocou de aba (o app troca o endereço junto). */
  onModeChange?: (mode: Mode) => void
}

export function Auth({ initialMode, onModeChange }: AuthProps = {}) {
  const { signUp, logIn, readSite, sessionEnded } = useStore()
  // Quem caiu aqui porque a sessão acabou já tem conta: abre direto em "Entrar".
  const [mode, setMode] = useState<Mode>(initialMode ?? (sessionEnded ? 'login' : 'signup'))
  // O pedido que a pessoa escreveu no chat do site (só olha: quem lê de vez é o app, depois de entrar).
  const [pending] = useState(() => peekPendingPrompt())
  const [step, setStep] = useState<Step>({ screen: 1, from: 0 })
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [company, setCompany] = useState('')
  const [site, setSite] = useState('')
  const [emailError, setEmailError] = useState('')
  const [siteError, setSiteError] = useState('')
  const [error, setError] = useState('')
  const [sending, setSending] = useState(false)
  const [aboutData, setAboutData] = useState(false)
  const accountTitle = useRef<HTMLHeadingElement>(null)
  const emailInput = useRef<HTMLInputElement>(null)
  const companyInput = useRef<HTMLInputElement>(null)
  const siteInput = useRef<HTMLInputElement>(null)

  const signup = mode === 'signup'
  const onCompany = signup && step.screen === 2
  // O botão só liga com o que falta à vista: campo vazio ou a regra da senha ainda cinza.
  const ready = !signup
    ? email.includes('@') && password.length > 0
    : onCompany
      ? company.trim() !== ''
      : name.trim() !== '' && email.includes('@') && password.length >= MIN_PASSWORD

  const switchMode = (next: Mode) => {
    if (next === mode) return
    setMode(next)
    setStep({ screen: 1, from: 0 })
    setError('')
    setEmailError('')
    onModeChange?.(next)
  }

  /** Troca a tela do cartão e põe o foco no lugar certo ainda dentro do toque, para o teclado do celular abrir. */
  const goTo = (screen: 1 | 2) => {
    flushSync(() => {
      setStep({ screen, from: screen === 2 ? 1 : -1 })
      setError('')
    })
    if (screen === 2) companyInput.current?.focus()
    else accountTitle.current?.focus()
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!ready || sending) return
    if (!onCompany && !EMAIL_FORMAT.test(email.trim())) {
      setEmailError(EMAIL_HINT)
      emailInput.current?.focus()
      return
    }
    if (signup && !onCompany) {
      goTo(2)
      return
    }
    const link = signup ? site.trim() : ''
    if (link && !looksLikeLink(link)) {
      setSiteError(LINK_HINT)
      siteInput.current?.focus()
      return
    }
    setError('')
    setSending(true)
    try {
      if (signup) await signUp({ name: name.trim(), email: email.trim(), password, company: company.trim() })
      else await logIn({ email: email.trim(), password })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
      setSending(false)
      return
    }
    // A conta já existe e o app já está abrindo. Ler o site é um extra: se falhar, a boas-vindas continua pedindo o link.
    if (link) void readSite(link).catch(() => undefined)
  }

  const emailField = (
    <Field
      label="E-mail"
      type="email"
      value={email}
      onChange={(value) => {
        setEmail(value)
        setEmailError('')
      }}
      autoComplete="email"
      maxLength={254}
      error={emailError}
      inputRef={emailInput}
    />
  )

  return (
    <div className="relative min-h-full overflow-hidden">
      {/* A tela já pinta pronta, sem entrar em fade: o texto aparece assim que o app abre (o maior texto da tela era o
          último a aparecer no celular). */}
      <main className="relative flex min-h-full flex-col items-center px-4 pb-8 pt-[max(2rem,env(safe-area-inset-top))]">
        {/* A assinatura em cores: aqui a luz da tela é a do logo. */}
        <Logo size={32} tone="color" />

        <div className="mt-12 w-full max-w-md text-center sm:mt-16">
          {/* Ela sempre se apresenta como IA. O título na voz da marca (Newsreader). */}
          <h1 className="font-serif text-[38px] font-normal leading-[1.05] tracking-[-0.02em] sm:text-[48px]">
            Oi! Eu sou a Luvela, uma IA.
          </h1>
          <p className="mt-3 text-[15px] text-slate-700">Eu aprendo como sua empresa funciona e fico de olho por você.</p>
        </div>

        {pending && (
          <p className="mt-6 w-full max-w-md break-words rounded-2xl bg-white px-4 py-3 text-left text-[15px] leading-relaxed text-slate-700 ring-1 ring-black/5">
            <span className="font-semibold text-mira-ink">Seu pedido:</span> “{preview(pending)}” — começamos por ele.
          </p>
        )}

        <form
          onSubmit={submit}
          noValidate
          className="mt-8 w-full max-w-md rounded-[28px] bg-white p-6 shadow-float ring-1 ring-black/5"
        >
          <div className="mb-5 flex rounded-full bg-slate-100 p-1">
            {(['signup', 'login'] as const).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={mode === m}
                onClick={() => switchMode(m)}
                className={`relative min-h-11 flex-1 rounded-full py-2 text-sm font-semibold transition-colors ${
                  mode === m ? 'text-mira-ink' : 'text-mira-muted hover:text-mira-ink'
                }`}
              >
                {mode === m && <motion.span layoutId="auth-mode" className="absolute inset-0 rounded-full bg-white shadow-sm" />}
                <span className="relative">{m === 'signup' ? 'Criar conta' : 'Entrar'}</span>
              </button>
            ))}
          </div>

          {sessionEnded && !signup && (
            <p role="status" className="mb-4 rounded-xl bg-mira-blue/5 px-4 py-3 text-sm text-mira-ink ring-1 ring-mira-blue/15">
              Sua sessão terminou. Entre de novo.
            </p>
          )}

          {signup ? (
            <motion.div
              key={step.screen}
              initial={step.from === 0 ? false : { opacity: 0, x: step.from * 16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.25, ease: EASE }}
            >
              <div className="mb-3 flex min-h-11 items-center gap-1">
                {onCompany && (
                  <button
                    type="button"
                    onClick={() => goTo(1)}
                    disabled={sending}
                    aria-label="Voltar"
                    className="-ml-3 flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 transition hover:bg-slate-100 hover:text-mira-ink disabled:opacity-60"
                  >
                    <ArrowLeft size={18} />
                  </button>
                )}
                <h2
                  ref={onCompany ? undefined : accountTitle}
                  tabIndex={-1}
                  className="flex-1 text-[15px] font-semibold focus:outline-none"
                >
                  {onCompany ? 'Sua empresa' : 'Sua conta'}
                </h2>
                <span className="text-[13px] text-mira-muted">{step.screen} de 2</span>
              </div>

              {onCompany ? (
                <div className="space-y-3">
                  <Field
                    label="Nome da empresa"
                    value={company}
                    onChange={setCompany}
                    autoComplete="organization"
                    maxLength={120}
                    inputRef={companyInput}
                  />
                  <Field
                    label="Link do site ou do Google Maps"
                    optional
                    value={site}
                    onChange={(value) => {
                      setSite(value)
                      setSiteError('')
                    }}
                    inputMode="url"
                    autoComplete="url"
                    maxLength={500}
                    hint="Eu leio e já aprendo o que vocês fazem."
                    error={siteError}
                    inputRef={siteInput}
                  />
                </div>
              ) : (
                <div className="space-y-3">
                  <Field label="Seu nome" value={name} onChange={setName} autoComplete="name" maxLength={120} />
                  {emailField}
                  <PasswordField
                    label="Senha"
                    value={password}
                    onChange={setPassword}
                    autoComplete="new-password"
                    minLength={MIN_PASSWORD}
                  />
                </div>
              )}
            </motion.div>
          ) : (
            <div className="space-y-3">
              {emailField}
              <PasswordField label="Senha" value={password} onChange={setPassword} autoComplete="current-password" />
            </div>
          )}

          {error && <Alert className="mt-4">{error}</Alert>}

          <button type="submit" disabled={!ready || sending} className="btn-primary mt-5 w-full py-3 text-sm">
            {sending ? 'Um instante…' : !signup ? 'Entrar' : onCompany ? 'Criar conta grátis' : 'Continuar'}
            <ArrowRight size={16} />
          </button>

          {signup && (
            <div className="mt-3 text-center">
              <p className="text-[13px] leading-5 text-mira-muted">Grátis e sem cartão. O que eu anotar, você confere e desfaz.</p>
              <button
                type="button"
                onClick={() => setAboutData(true)}
                className="mt-0.5 min-h-11 rounded-full px-3 text-[13px] font-semibold text-mira-blue underline-offset-4 transition hover:underline"
              >
                Como eu cuido dos seus dados
              </button>
            </div>
          )}
        </form>
      </main>

      <Sheet
        open={aboutData}
        onClose={() => setAboutData(false)}
        title="Como eu cuido dos seus dados"
        heading={<h2 className="text-lg font-semibold tracking-tight">Como eu cuido dos seus dados</h2>}
      >
        <ul className="mt-3 space-y-3">
          {PROMISES.map(({ icon: Icon, text }) => (
            <li key={text} className="flex items-start gap-3 text-[15px] leading-relaxed text-slate-700">
              <span
                aria-hidden="true"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-mira-ink/[.06] text-mira-ink"
              >
                <Icon size={17} />
              </span>
              <span className="pt-1.5">{text}</span>
            </li>
          ))}
        </ul>
        <button type="button" onClick={() => setAboutData(false)} className="btn-secondary mt-6 min-h-11 w-full text-sm">
          Entendi
        </button>
      </Sheet>
    </div>
  )
}

interface FieldProps {
  label: string
  value: string
  onChange: (v: string) => void
  type?: 'text' | 'email'
  inputMode?: 'url'
  autoComplete?: string
  maxLength?: number
  /** Põe "(opcional)" ao lado do nome do campo. */
  optional?: boolean
  hint?: string
  /** Erro embaixo do campo, em vermelho, no lugar da dica. */
  error?: string
  inputRef?: Ref<HTMLInputElement>
}

function Field({ label, value, onChange, type = 'text', inputMode, autoComplete, maxLength, optional, hint, error, inputRef }: FieldProps) {
  const id = useId()
  const note = error || hint
  // E-mail e link não levam maiúscula nem correção automática do teclado do celular.
  const address = type === 'email' || inputMode === 'url'
  return (
    <div className="text-left">
      <label htmlFor={id} className="text-sm font-medium text-slate-700">
        {label}
        {optional && <span className="font-normal text-mira-muted"> (opcional)</span>}
      </label>
      <input
        ref={inputRef}
        id={id}
        type={type}
        inputMode={inputMode}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        autoComplete={autoComplete}
        maxLength={maxLength}
        autoCapitalize={address ? 'none' : undefined}
        autoCorrect={address ? 'off' : undefined}
        spellCheck={address ? false : undefined}
        aria-invalid={error ? true : undefined}
        aria-describedby={note ? `${id}-note` : undefined}
        className={`mt-1 block min-h-11 w-full rounded-xl bg-slate-50 px-3.5 text-[16px] ring-1 transition focus:bg-white focus:outline-none focus:ring-2 ${
          error ? 'ring-red-300 focus:ring-red-500' : 'ring-slate-200 focus:ring-mira-blue'
        }`}
      />
      {note && (
        <span id={`${id}-note`} className={`mt-1.5 block text-[13px] leading-5 ${error ? 'text-red-600' : 'text-mira-muted'}`}>
          {note}
        </span>
      )}
    </div>
  )
}
