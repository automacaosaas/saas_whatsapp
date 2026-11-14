import { ArrowRight, CircleCheck, Download, Eye, History, KeyRound, LogOut, Mic, Plug, Sparkles, Trash2 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useId, useState } from 'react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Confirm } from '../components/Confirm'
import { ActivityTimeline } from '../components/privacy/ActivityTimeline'
import { DeleteAccount } from '../components/privacy/DeleteAccount'
import { PasswordForm } from '../components/privacy/PasswordForm'
import { VoicePrivacy } from '../components/privacy/VoicePrivacy'
import { Stagger } from '../components/Stagger'
import { Alert, ConnectorIcon, PageHeader, Toggle } from '../components/ui'
import { api } from '../lib/api'
import { saveFile } from '../lib/download'
import { listItem } from '../lib/motion'
import { permissionLabels } from '../lib/permissions'
import { useStore } from '../lib/store'
import type { LearningSettings, Plan } from '../lib/types'

const EXPORT_FILE = 'luvela-dados.json'

const linkClass =
  'mt-3 inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-mira-blue transition-colors hover:text-mira-ink'

function Section({ icon: Icon, title, danger, children }: { icon: LucideIcon; title: string; danger?: boolean; children: ReactNode }) {
  const id = useId()
  return (
    <motion.section
      variants={listItem}
      aria-labelledby={id}
      className={`rounded-3xl bg-white p-4 ring-1 sm:p-5 ${danger ? 'ring-red-200' : 'ring-black/10'}`}
    >
      <h2 id={id} className="flex items-center gap-2.5 font-semibold">
        <span
          aria-hidden="true"
          className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
            danger ? 'bg-red-50 text-red-600' : 'bg-mira-ink/[.06] text-mira-ink'
          }`}
        >
          <Icon size={18} />
        </span>
        {title}
      </h2>
      <div className="mt-3">{children}</div>
    </motion.section>
  )
}

type LearningKey = 'sleep' | 'network'

const SLEEP_TITLE = 'Organizar meu Cérebro à noite'
const NETWORK_TITLE = 'Ajudar a melhorar a Luvela'

/** O que a noite faz, só com o que o código faz agora: com ou sem o serviço de IA, e no Grátis uma vez por semana. */
function SleepText({ settings, plan }: { settings: LearningSettings; plan: Plan | undefined }) {
  if (!settings.sleep) {
    return <p>Desligado: à noite eu não releio nada. O que você me conta no chat continua sendo anotado na hora.</p>
  }
  const when = plan === 'free' ? 'Uma vez por semana, na noite de domingo,' : 'De madrugada,'
  if (!settings.sleepAi) {
    return (
      <>
        <p>
          {when} eu confiro os lembretes que você marca sempre do mesmo jeito e sugiro deixar cada um se repetindo
          sozinho. De manhã, você confere: nada muda sem o seu ok.
        </p>
        <p>Por enquanto, isso é feito só com regras: nada vai para o serviço de IA.</p>
      </>
    )
  }
  return (
    <>
      <p>
        {when} eu releio o que você me contou e preparo sugestões para o seu Cérebro: o que você disse e eu ainda não
        tinha anotado e os lembretes que você marca sempre do mesmo jeito. De manhã, você confere cada uma: nada muda
        sem o seu ok.
      </p>
      <p>
        Para isso, as mensagens que você me mandou e o Cérebro vão para o serviço de IA, sem a camada Clientes e sem as
        mensagens em que eu reconheço dado de cliente (um nome que está em Clientes, telefone, e-mail ou CPF de outra
        pessoa), com CNPJ e números de cartão escondidos.
      </p>
    </>
  )
}

function NetworkText({ on }: { on: boolean }) {
  if (!on) return <p>Desligado: a sua empresa fica fora dessas contagens a partir da próxima semana.</p>
  return (
    <p>
      Uma vez por semana, eu somo algumas contagens de uso da sua empresa com as de outras do mesmo ramo (por exemplo,
      quantas sugestões foram aceitas), sempre de pelo menos 5 empresas juntas. Nenhum texto, nome, valor ou mensagem da
      sua empresa entra nessas contagens, e nada do WhatsApp. A equipe da Luvela usa isso para melhorar as perguntas e
      sugestões de cada ramo.
    </p>
  )
}

function LearningRow({
  title,
  on,
  busy,
  onToggle,
  children,
}: {
  title: string
  on: boolean
  busy: boolean
  onToggle: () => void
  children: ReactNode
}) {
  return (
    <li className="flex items-start gap-3 py-3">
      <div className="min-w-0 flex-1">
        <p className="text-sm font-semibold">{title}</p>
        <div className="mt-1 space-y-1.5 text-sm leading-relaxed text-slate-600">{children}</div>
        {busy && (
          <p role="status" className="mt-1 text-xs text-mira-muted">
            Salvando…
          </p>
        )}
      </div>
      <div className="pt-0.5">
        <Toggle on={on} onChange={onToggle} label={title} />
      </div>
    </li>
  )
}

/**
 * "Como eu fico melhor": as chaves do aprendizado da empresa. Só aparece quando o recurso está ligado no servidor (sem
 * ele, nada acontece à noite, e a chave só confundiria). Mudar uma chave entra no Histórico.
 */
function LearningSection({ plan, onChanged }: { plan: Plan | undefined; onChanged: () => void }) {
  const [settings, setSettings] = useState<LearningSettings | null>(null)
  const [saving, setSaving] = useState<LearningKey | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    api
      .learningSettings()
      .then((loaded) => {
        if (alive) setSettings(loaded)
      })
      .catch(() => undefined) // fora do ar ou sem o recurso: a seção simplesmente não aparece
    return () => {
      alive = false
    }
  }, [])

  if (!settings || !(settings.sleepAvailable || settings.networkAvailable)) return null

  const toggle = async (key: LearningKey) => {
    if (saving) return
    setSaving(key)
    setError('')
    try {
      const change = key === 'sleep' ? { sleep: !settings.sleep } : { network: !settings.network }
      setSettings(await api.setLearningSettings(change))
      onChanged()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
    } finally {
      setSaving(null)
    }
  }

  return (
    <Section icon={Sparkles} title="Como eu fico melhor">
      <p className="text-sm text-mira-muted">Com o tempo, eu fico mais útil para a sua empresa. Você escolhe como:</p>
      <ul className="mt-1 divide-y divide-slate-100">
        {settings.sleepAvailable && (
          <LearningRow title={SLEEP_TITLE} on={settings.sleep} busy={saving === 'sleep'} onToggle={() => void toggle('sleep')}>
            <SleepText settings={settings} plan={plan} />
          </LearningRow>
        )}
        {settings.networkAvailable && (
          <LearningRow
            title={NETWORK_TITLE}
            on={settings.network}
            busy={saving === 'network'}
            onToggle={() => void toggle('network')}
          >
            <NetworkText on={settings.network} />
          </LearningRow>
        )}
      </ul>
      {error && <Alert className="mt-3">{error}</Alert>}
    </Section>
  )
}

/** Privacidade e segurança: o que a Luvela sabe, o que pode fazer, o que fez, e o controle total dos dados. */
export function Privacy() {
  const { me, brain, connectors, logOutEverywhere } = useStore()
  // Toda ação daqui entra no histórico; mudar a versão recarrega a lista para ela aparecer na hora.
  const [historyVersion, setHistoryVersion] = useState(0)
  const [exporting, setExporting] = useState(false)
  const [exported, setExported] = useState(false)
  const [exportError, setExportError] = useState('')
  const [confirmLogout, setConfirmLogout] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const total = brain.reduce((n, layer) => n + layer.facts.length, 0)
  // Só as conectadas aparecem, com o nível; as outras viram uma linha (as que chegam em breve nem contam).
  const linked = connectors.filter((c) => c.connected)
  const othersOff = connectors.some((c) => !c.connected && !c.comingSoon)
  const touchHistory = () => setHistoryVersion((v) => v + 1)

  const download = async () => {
    setExporting(true)
    setExported(false)
    setExportError('')
    try {
      const data = await api.exportData()
      saveFile(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), EXPORT_FILE)
      setExported(true)
      touchHistory()
    } catch (err) {
      setExportError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
    } finally {
      setExporting(false)
    }
  }

  const logoutAll = async () => {
    setLoggingOut(true)
    setLogoutError('')
    try {
      await logOutEverywhere()
    } catch (err) {
      setLogoutError(err instanceof Error ? err.message : 'Algo deu errado. Tente de novo.')
      setConfirmLogout(false)
      setLoggingOut(false)
    }
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto">
      {/* Espaço embaixo para o fim da tela rolar para cima da Íris, que flutua no canto. */}
      <div className="mx-auto max-w-3xl px-4 pb-28 pt-8 sm:px-5">
        <PageHeader
          title="Privacidade e segurança"
          subtitle="Você manda nos dados da sua empresa. Aqui está o que eu sei, o que eu posso fazer e as ações importantes que eu fiz."
        />

        <Stagger className="space-y-4">
          <Section icon={Eye} title="O que a Luvela sabe">
            <p className="text-sm text-mira-muted">
              {total === 0
                ? 'Ainda não guardei nenhuma informação sobre a sua empresa.'
                : `Guardo ${total} ${total === 1 ? 'informação' : 'informações'} sobre a sua empresa, separadas em camadas no Cérebro:`}
            </p>
            <ul className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5">
              {brain.map((layer) => (
                <li key={layer.id} className="rounded-2xl bg-mira-bg px-3 py-2.5">
                  <span className="block text-xl font-bold tabular-nums">{layer.facts.length}</span>
                  <span className="block truncate text-xs text-mira-muted">{layer.title}</span>
                </li>
              ))}
            </ul>
            <p className="mt-3 text-sm leading-relaxed text-slate-600">
              Nas respostas para clientes e nos carrosséis, eu só uso Identidade, Canais e Financeiro. Clientes e Rotinas
              ficam só entre nós: quando eu anoto pela conversa um CPF, quem deve quanto ou o nome de alguém que está em
              Clientes, vai para Clientes. Chave Pix, banco, conta e link de pagamento só passam a valer depois do seu
              ok. Sozinha, eu só anoto, corrijo e marco o que saiu das suas mensagens: os números, contatos e links têm
              de estar nelas. O resto vira um cartão para você decidir, e apagar é sempre com o seu ok. Um pedido
              escondido num site ou numa nota fiscal não vale como pedido seu.{' '}
              {me?.agentMode === 'ai'
                ? 'Com a IA ligada, eu envio ao serviço de IA as informações que cada tarefa usa.'
                : me?.voice?.enabled
                  ? `Estou no modo demonstração: respondo com exemplos. Só os seus áudios saem daqui, para virar texto${
                      me.voice.provider ? ` na ${me.voice.provider}` : ''
                    }.`
                  : 'Estou no modo demonstração: respondo com exemplos e nada vai para um serviço de IA.'}
            </p>
            <Link to="/cerebro" className={linkClass}>
              Abrir o Cérebro <ArrowRight size={15} />
            </Link>
          </Section>

          <LearningSection plan={me?.plan} onChanged={touchHistory} />

          <Section icon={Plug} title="Conexões e permissões">
            <p className="text-sm text-mira-muted">
              Você escolhe o que eu posso fazer em cada ferramenta e pode desligar quando quiser.
            </p>
            {linked.length === 0 ? (
              <p className="mt-2 text-sm text-slate-600">Ainda não estou ligada a nenhuma ferramenta.</p>
            ) : (
              <ul className="mt-2 divide-y divide-slate-100">
                {linked.map((c) => (
                  <li key={c.id} className="flex items-center gap-3 py-2.5">
                    <ConnectorIcon id={c.id} size="sm" />
                    <span className="min-w-0 flex-1 truncate text-sm font-medium">{c.name}</span>
                    <span className="shrink-0 text-xs font-medium text-emerald-700">{permissionLabels[c.permission].label}</span>
                  </li>
                ))}
              </ul>
            )}
            {linked.length > 0 && othersOff && (
              <p className="mt-1 text-sm text-mira-muted">As outras ferramentas estão desligadas.</p>
            )}
            <Link to="/conexoes" className={linkClass}>
              Mudar em Conexões <ArrowRight size={15} />
            </Link>
          </Section>

          <Section icon={Mic} title="Voz">
            <VoicePrivacy />
          </Section>

          <Section icon={History} title="Histórico">
            <p className="mb-3 text-sm text-mira-muted">
              Aqui ficam as ações importantes, como conexões, propostas, rotinas, plano, leitura do site, carrosséis criados e
              apagados, seus dados e sua senha.
            </p>
            <ActivityTimeline version={historyVersion} />
          </Section>

          <Section icon={Download} title="Seus dados">
            <p className="text-sm leading-relaxed text-mira-muted">
              Baixe um arquivo com tudo o que é seu: conta, Cérebro, conexões, rotinas, conversas comigo, carrosséis e
              histórico. A senha não vai junto.
            </p>
            <p className="mt-2 text-sm leading-relaxed text-mira-muted">
              Apagar é de verdade: quando você apaga uma informação do Cérebro, o texto dela (com ou sem acento) e os
              nomes, contatos, chaves ou números longos que ela tinha viram “[apagado a seu pedido]” também nas
              conversas, nos recibos, nos avisos, nos lembretes e neste arquivo. Uma frase sua escrita de outro jeito pode
              ficar na conversa: no Chat, você pode apagar a conversa inteira. Carrosséis e notas fiscais guardadas
              continuam como estão.
            </p>
            <button type="button" onClick={() => void download()} disabled={exporting} className="btn-secondary mt-3 min-h-11 px-5 text-sm">
              <Download size={16} /> {exporting ? 'Preparando…' : 'Baixar meus dados'}
            </button>
            {exported && (
              <p role="status" className="mt-3 flex items-center gap-2 text-sm text-emerald-700">
                <CircleCheck size={16} aria-hidden="true" /> Pronto! Baixei o arquivo {EXPORT_FILE}.
              </p>
            )}
            {exportError && <Alert className="mt-3">{exportError}</Alert>}
          </Section>

          <Section icon={KeyRound} title="Segurança">
            <p className="mb-4 text-sm leading-relaxed text-mira-muted">
              Este navegador guarda uma marca de segurança (um cookie só para isso): se alguém ficar tentando adivinhar a
              sua senha, você continua conseguindo entrar por aqui. Trocar a senha troca essa marca.
            </p>
            <PasswordForm onChanged={touchHistory} />
            <div className="mt-6 border-t border-slate-100 pt-5">
              <p className="text-sm font-semibold">Sair de todos os aparelhos</p>
              <p className="mt-0.5 text-sm text-mira-muted">
                Encerra a sessão em todos os aparelhos, inclusive neste. Para voltar, é só entrar com seu e-mail e senha.
              </p>
              {logoutError && <Alert className="mt-3">{logoutError}</Alert>}
              <button type="button" onClick={() => setConfirmLogout(true)} className="btn-secondary mt-3 min-h-11 px-5 text-sm">
                <LogOut size={16} /> Sair de todos os aparelhos
              </button>
            </div>
          </Section>

          <Section icon={Trash2} title="Apagar conta" danger>
            <DeleteAccount />
          </Section>
        </Stagger>
      </div>

      <Confirm
        open={confirmLogout}
        title="Sair de todos os aparelhos?"
        confirmLabel="Sair de todos"
        busyLabel="Saindo…"
        busy={loggingOut}
        onConfirm={() => void logoutAll()}
        onClose={() => setConfirmLogout(false)}
      >
        Você vai precisar entrar de novo aqui e em qualquer outro aparelho.
      </Confirm>
    </div>
  )
}
