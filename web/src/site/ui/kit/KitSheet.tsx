import type { CSSProperties, ReactNode } from 'react'
import { AGENDA, CABECALHO_IA, EMPRESAS, ETIQUETA_IA, PESSOAS, PIX, SEU_CELULAR } from '../../data/cenario'
import { Icon } from '../Icon'
import { MainCta } from '../MainCta'
import { Phone } from '../Phone'
import { PhysicalCard } from '../PhysicalCard'
import { Pill } from '../Pill'
import { SceneTag } from '../SceneTag'
import { SectionHeader } from '../SectionHeader'
import { SiteLogo } from '../SiteLogo'
import { TwoTone } from '../TwoTone'
import { AgendaPage, ApprovalCard, Bubble, GenericQr, NotaFiscal, NoticeCard, PixCard, Receipt } from '../objects'

/**
 * A folha do kit: cada primitiva e cada objeto físico, no papel e na noite. Não faz parte da página: serve para
 * conferir o kit de uma vez (um teste a renderiza; para ver, renderize `<KitSheet />` com o site.css) e de exemplo de uso
 * para quem monta as seções. O layout da própria folha usa `style` (o Tailwind do site não lê esta pasta).
 */

const band = (tone: 'papel' | 'noite'): CSSProperties => ({
  padding: '56px 48px',
  background: tone === 'noite' ? 'var(--noite)' : 'var(--papel)',
  color: tone === 'noite' ? 'var(--luar)' : 'var(--texto)',
})
const row: CSSProperties = { display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 28, marginTop: 28 }
const caption = (tone: 'papel' | 'noite'): CSSProperties => ({ color: tone === 'noite' ? 'var(--escuro-apagado)' : 'var(--apagado)', marginTop: 40 })

function Group({ title, tone, children }: { title: string; tone: 'papel' | 'noite'; children: ReactNode }) {
  return (
    <div>
      <p className="t-label" style={caption(tone)}>
        {title}
      </p>
      <div style={row}>{children}</div>
    </div>
  )
}

/** A tela de quem fala com a empresa: uma conversa genérica, nos nossos tons. */
export function SampleConversa() {
  return (
    <>
      <div className="lv-screen-head lv-screen-head--branco" aria-hidden="true">
        <Icon name="chevron-left" size={18} className="lv-screen-head__back" />
        <span className="lv-avatar">
          <Icon name="store" size={16} />
        </span>
        <span>
          <span className="lv-screen-head__name">{EMPRESAS.studioBela.nome}</span>
          <span className="lv-screen-head__sub">{CABECALHO_IA}</span>
        </span>
      </div>
      <ol className="lv-thread">
        <li>
          <Bubble from="eu" decorative={false}>
            Oi! Tem horário amanhã à tarde pra corte?
          </Bubble>
        </li>
        <li>
          <Bubble from="outro" decorative={false}>
            Oi, {PESSOAS.marina.nome}! Sou a Luvela, assistente virtual (IA) {EMPRESAS.studioBela.de}. Amanhã tem 14h ou 16h30. Qual prefere?
          </Bubble>
        </li>
        <li>
          <Bubble from="eu" decorative={false}>
            14h, por favor.
          </Bubble>
        </li>
        <li>
          <Bubble from="outro" decorative={false}>
            Prontinho, {PESSOAS.marina.nome}! Sexta, às 14h. Até lá!
          </Bubble>
        </li>
      </ol>
      <div className="lv-screen-bar" aria-hidden="true">
        <span className="lv-field">Mensagem</span>
        <Icon name="send" size={18} />
      </div>
    </>
  )
}

/** A tela do dono: o app da Luvela. */
export function SampleApp() {
  return (
    <>
      <div className="lv-screen-head" aria-hidden="true">
        <span className="lv-icon-tile lv-icon-tile--branco">
          <SiteLogo variant="symbol-small" tone="noite" height={15} />
        </span>
        <span>
          <span className="lv-screen-head__name">Luvela</span>
          <span className="lv-screen-head__sub">IA</span>
        </span>
      </div>
      <ol className="lv-thread">
        <li>
          <Bubble from="outro" decorative={false}>
            A {PESSOAS.marina.nome} quer corte amanhã, às 14h. O horário está livre.
          </Bubble>
        </li>
        <li>
          <ApprovalCard question="Marcar este horário?" detail={`${PESSOAS.marina.nome} · corte · sex., 14h`} accept="Marcar" decorative={false} />
        </li>
        <li>
          <Receipt text={`Horário marcado: ${PESSOAS.marina.nome}, sex., 14h`} undo decorative={false} />
        </li>
        <li>
          <Bubble from="outro" decorative={false}>
            Avisei a {PESSOAS.marina.nome}. Já está na sua agenda.
          </Bubble>
        </li>
      </ol>
      <div className="lv-screen-bar lv-screen-bar--app" aria-hidden="true">
        <span className="lv-field">Escreva para a Luvela…</span>
        <span className="lv-usage-moon" />
        <span className="lv-round">
          <Icon name="mic" size={16} />
        </span>
      </div>
    </>
  )
}

function Objects({ tone }: { tone: 'papel' | 'noite' }) {
  return (
    <>
      <Group title="Cartões da Luvela: aprovação, aviso, recibo" tone={tone}>
        <ApprovalCard question="Marcar este lembrete?" detail="Ligar para o fornecedor · sex., 9h" accept="Marcar" mark />
        <ApprovalCard question="Enviar esta cobrança?" detail={`Pix · ${PIX.valor} · ${PIX.pagador}`} accept="Enviar" size="sm" />
        <NoticeCard title="Ligar para o fornecedor" body="Você me pediu para lembrar hoje às 9h." />
        <div style={{ display: 'grid', gap: 12, justifyItems: 'start' }}>
          <Receipt text="Lembrete marcado" undo />
          <Receipt text={`Pix recebido: ${PIX.valor} · ${PIX.pagador}`} tone="recebido" />
        </div>
      </Group>
      <Group title="Balões" tone={tone}>
        <div style={{ display: 'grid', gap: 8, width: 300 }}>
          <Bubble from="outro">Vocês abrem sábado?</Bubble>
          <Bubble from="eu" tag={ETIQUETA_IA} time="10:02">
            Abrimos, das 9h às 13h.
          </Bubble>
        </div>
      </Group>
      <Group title="Pix, nota fiscal, agenda, QR genérico" tone={tone}>
        <PixCard payee={PIX.recebedor} amount={PIX.valor} />
        <div style={{ width: 234 }}>
          <PixCard payee={PIX.recebedor} amount={PIX.valor} size="compact" />
        </div>
        <PixCard payee={PIX.recebedor} amount={PIX.valor} size="mini" />
        <NotaFiscal face="papel" />
        <NotaFiscal face="lida" />
        <NotaFiscal face="papel" size="mini" />
        <NotaFiscal face="papel" size="thumb" />
        <AgendaPage weekday={AGENDA.diaDaSemana} day={AGENDA.dia} rows={AGENDA.linhas} />
        <AgendaPage weekday={AGENDA.diaDaSemana} day={AGENDA.dia} rows={[AGENDA.linhas[1]]} size="mini" />
        <GenericQr size={72} tone={tone === 'noite' ? 'luar' : 'noite'} />
      </Group>
      <Group title="Cartão físico: materiais, espessura, profundidade" tone={tone}>
        {(['branco', 'papel', 'luar', 'noite'] as const).map((material) => (
          <PhysicalCard key={material} material={material} thickness={2} elevation={2} sheen style={{ width: 150, padding: 16 }}>
            <span className="t-mono">{material}</span>
            <p style={{ margin: '18px 0 0', fontSize: 14, fontWeight: 600 }}>espessura 2</p>
          </PhysicalCard>
        ))}
        <PhysicalCard material="branco" depth="mid" rotate={-3} style={{ width: 130, padding: 16 }}>
          <span className="t-mono">mid · −3°</span>
        </PhysicalCard>
        <PhysicalCard material="branco" depth="back" style={{ width: 110, height: 70 }} />
        <PhysicalCard material="luar" radius="sm" style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '10px 14px 10px 10px' }}>
          <span className="lv-icon-tile lv-icon-tile--anil">
            <Icon name="bot" size={18} />
          </span>
          <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--noite)' }}>Sou a Luvela, uma IA.</span>
        </PhysicalCard>
      </Group>
      <Group title="Pílulas" tone={tone}>
        <Pill tone="branco" icon="message-circle" rotate={-4}>
          WhatsApp
        </Pill>
        <Pill tone="branco" icon="qr-code" rotate={3}>
          Pix
        </Pill>
        <Pill tone="branco" icon="calendar-days">
          Agenda
        </Pill>
        <Pill tone="papel">Papel</Pill>
        <Pill tone="noite">Noite</Pill>
        <Pill tone="luar">Luar</Pill>
        <Pill tone="contorno">Contorno</Pill>
        <Pill tone="estado">Abre em breve</Pill>
        <Pill as="button" tone="branco" pressed>
          Cliente pede horário
        </Pill>
        <Pill as="button" tone="branco" pressed={false}>
          Cobrança no Pix
        </Pill>
        <Pill tone="papel" size="sm">
          sm
        </Pill>
        <Pill tone="noite" size="lg">
          lg
        </Pill>
      </Group>
      <Group title="Ação principal: app e vitrine" tone={tone}>
        <MainCta place={tone === 'noite' ? 'hero' : 'planos'} mode="app" />
        <MainCta place="comecar" mode="app" />
        <MainCta place="hero" mode="vitrine" />
        <div className="nav__pill nav__conta" style={{ position: 'static' }}>
          <MainCta place="nav" mode="app" />
        </div>
      </Group>
      <Group title="Logo: sempre o arquivo desenhado, em uma cor" tone={tone}>
        <SiteLogo variant="lockup" tone={tone === 'noite' ? 'luar' : 'noite'} height={30} label="Luvela" />
        <SiteLogo variant="lockup-small" tone={tone === 'noite' ? 'luar' : 'noite'} height={22} />
        <SiteLogo variant="symbol-medium" tone={tone === 'noite' ? 'luar' : 'noite'} height={40} />
        <SiteLogo variant="symbol-small" tone={tone === 'noite' ? 'luar' : 'noite'} height={20} />
        <SiteLogo variant="wordmark" tone={tone === 'noite' ? 'luar' : 'noite'} height={24} />
      </Group>
    </>
  )
}

export function KitSheet() {
  return (
    <main data-kit-sheet="">
      <section style={band('papel')} data-kit-band="papel">
        <SectionHeader id="kit" label="Kit" title={['Objetos físicos.', 'No papel.']} sub="Cada primitiva e cada objeto do site, como saem do servidor." />
        <Objects tone="papel" />
        <Group title="Celulares: grafite (cliente) e titânio (você)" tone="papel">
          <div style={{ display: 'flex', gap: 56, padding: '24px 24px 48px', alignItems: 'flex-start' }}>
            <Phone size="lg" finish="grafite" time="10:02" label={`${PESSOAS.marina.celular}: conversa com o ${EMPRESAS.studioBela.nome}`} screen="conversa">
              <SampleConversa />
            </Phone>
            <Phone size="lg" finish="titanio" time="10:03" label={`${SEU_CELULAR}: app da Luvela`} screen="app">
              <SampleApp />
            </Phone>
            <Phone size="sm" finish="grafite" time="10:02" label="Celular pequeno: conversa" screen="conversa">
              <SampleConversa />
            </Phone>
            <Phone size="sm" finish="titanio" time="10:03" label="Celular pequeno: app" screen="app">
              <SampleApp />
            </Phone>
          </div>
        </Group>
        <Group title="Etiqueta das cenas e títulos" tone="papel">
          <SceneTag />
          <TwoTone as="p" first="É uma IA. Pede o seu ok." second="Deixa recibo. Seus dados são seus." tone="claro" size="statement" />
        </Group>
      </section>
      <section style={band('noite')} data-kit-band="noite" data-surface="noite">
        <SectionHeader id="kit-noite" label="Kit" title={['Objetos físicos.', 'Na noite.']} tone="noite" sub="As sombras viram sombra de noite; o foco e a pílula de estado trocam de cor." />
        <Objects tone="noite" />
        <Group title="Título do herói" tone="noite">
          <TwoTone as="p" first="Sua empresa em órbita." second="A Luvela no centro." tone="noite" size="h1" />
        </Group>
      </section>
    </main>
  )
}
