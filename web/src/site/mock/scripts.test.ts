import { describe, expect, it } from 'vitest'
import actionsPy from '../../../../app/services/business/actions.py?raw'
import agentPy from '../../../../app/services/business/agent_service.py?raw'
import catalogPy from '../../../../app/services/business/catalog.py?raw'
import remindersPy from '../../../../app/services/business/reminders.py?raw'
import watchPy from '../../../../app/services/business/watch.py?raw'
import documentsPy from '../../../../app/services/fiscal/documents.py?raw'
import actionCard from '../../components/ActionCard.tsx?raw'
import chatThread from '../../components/ChatThread.tsx?raw'
import documentReview from '../../components/DocumentReview.tsx?raw'
import documentSheet from '../../components/DocumentSheet.tsx?raw'
import documentsMonth from '../../components/DocumentsMonth.tsx?raw'
import noticeFeed from '../../components/NoticeFeed.tsx?raw'
import promptBox from '../../components/PromptBox.tsx?raw'
import brainPage from '../../pages/Brain.tsx?raw'
import { gapLine } from '../../lib/company'
import { formatMoney } from '../../lib/documents'
import { describeWhen, doneReceipt, moneyText, snoozeOptions, snoozeReceipt, whenText } from '../../lib/reminders'
import type { Reminder } from '../../lib/types'
import { voiceCopy } from '../../lib/voice'
import { fill } from '../brand'
import { EXAMPLE_CARDS } from '../sections/paraquem/examples'
import uiSource from './ui.tsx?raw'
import {
  COMPOSER_PLACEHOLDER,
  S1_TEXT,
  S2_TEXT,
  S3_STEPS,
  S3_TEXT,
  S4_STEPS,
  S4_TEXT,
  S5_STEPS,
  S5_TEXT,
  S6_STEPS,
  S6_TEXT,
  buildS1,
  buildS2,
  clockText,
} from './scripts'
import type { SceneStep } from './timeline'
import { typingSchedule } from './typing'

// Os roteiros das cenas (docs/MIRA_SITE.md, seção 9): toda frase que imita o app é a frase do código (do app ou do
// servidor), e as datas batem com o dia da semana. Os pedidos são feitos na segunda, 9 nov 2026; a S5 é na sexta, 13.

const MONDAY = new Date('2026-11-09T12:00:00-03:00')
const FRIDAY_9H = new Date(S5_TEXT.now)

const increasing = (steps: readonly SceneStep[]) => steps.every((s, i) => i === 0 || s.at >= steps[i - 1].at)

describe('S1 · Conversa', () => {
  it('o recibo do lembrete é o do servidor, com a data do dia 20 (uma sexta)', () => {
    const when = describeWhen(new Date(S1_TEXT.reminder.due), MONDAY)
    expect(when).toBe('sex., 20 nov, 10h')
    expect(S1_TEXT.reminder.receipt).toBe(`Lembrete marcado: ${S1_TEXT.reminder.title} · ${when}`)
    expect(actionsPy).toContain('return f"Lembrete marcado: {reminder.title} · {when}{tail}"')
    expect(S1_TEXT.typed).toContain('dia 20 às 10h')
  })

  it('"Desfazer" deixa a linha do app; a anotação tem o texto do recibo do servidor', () => {
    expect(actionCard).toContain("return title ? `Lembrete desfeito: ${title}` : 'Lembrete desfeito'")
    expect(S1_TEXT.reminder.undone).toBe(`Lembrete desfeito: ${S1_TEXT.reminder.title}`)
    expect(actionsPy).toContain('receipt = f"Anotei no Cérebro: {fact.text}"')
    expect(S1_TEXT.note.receipt.startsWith('Anotei no Cérebro: ')).toBe(true)
  })

  it('a espera é a do teste (7 s em 2×), e os tempos do roteiro batem com a seção 9.3', () => {
    const s1 = buildS1()
    expect(s1.steps.map((s) => [s.do, s.at])).toEqual([
      ['type', 300],
      ['ghostSend', 3500],
      ['send', 3900],
      ['think', 4200],
      ['reply', 7700],
      ['receiptReminder', 8000],
      ['receiptNote', 8300],
      ['end', 8600],
    ])
    expect(s1.timeBar).toMatchObject({ seconds: 7, speed: 2, from: 4200, to: 7700, end: '~7 s · teste interno' })
    expect(s1.timeBar?.spoken).toBe('No teste interno, cerca de 7 segundos do pedido aos recibos.')
    expect(s1.proof?.label).toBe('Teste interno: ~7 s do pedido aos recibos')
  })

  it('a digitação acaba antes de o ponteiro ir até o enviar', () => {
    const s1 = buildS1()
    const schedule = typingSchedule(S1_TEXT.typed, 20261109, { maxMs: s1.typingMaxMs })
    expect(300 + schedule[schedule.length - 1]).toBeLessThanOrEqual(s1.steps.find((s) => s.do === 'ghostSend')!.at)
  })

  it('sem o número do teste: sem barra, sem ficha e sem dizer "teste"', () => {
    const s1 = buildS1(null)
    expect(s1.timeBar).toBeNull()
    expect(increasing(s1.steps)).toBe(true)
  })

  it('a caixa de escrever tem a dica da caixa compacta do app', () => {
    expect(promptBox).toContain(`'${fill(COMPOSER_PLACEHOLDER)}'`)
    expect(chatThread).toContain('Pensando a fundo')
  })
})

describe('S2 · Voz', () => {
  it('a conta a pagar é a do servidor: valor com o espaço que não quebra e sexta, 13 nov', () => {
    const when = describeWhen(new Date(S2_TEXT.payable.due), MONDAY)
    expect(when).toBe('sex., 13 nov, 9h')
    expect(S2_TEXT.payable.receipt).toBe(
      `Conta a pagar marcada: ${S2_TEXT.payable.title} · ${moneyText(S2_TEXT.payable.amountCents)} · ${when}`,
    )
    expect(actionsPy).toContain('return f"Conta a pagar marcada: {reminder.title}{amount} · {when}{tail}"')
  })

  it('as frases da caixa são as do app (entendendo, conferir)', () => {
    expect(S2_TEXT.check).toBe(voiceCopy.check)
    expect(uiSource).toContain(voiceCopy.sending)
    expect(S2_TEXT.heard).toContain('sexta às 9h')
  })

  it('o relógio vai até a duração do áudio do teste, em 2×', () => {
    const s2 = buildS2()
    expect(s2.audioSeconds).toBe(7)
    expect(s2.recordTo - s2.recordFrom).toBe(3500)
    expect(s2.timeBar?.end).toBe('áudio de 7 s · teste interno')
    expect(clockText(7)).toBe('0:07')
    expect(clockText(65)).toBe('1:05')
    expect(increasing(s2.steps)).toBe(true)
    expect(s2.steps.at(-1)?.do).toBe('end')
  })

  it('sem o teste, um áudio de exemplo sem barra', () => {
    const s2 = buildS2(null)
    expect(s2.timeBar).toBeNull()
    expect(s2.proof).not.toBeNull() // a ficha vem do metrics.json de verdade (o argumento só troca o roteiro)
  })
})

describe('S3 · Cérebro', () => {
  it('o cartão, o trabalho e o recibo são os da conversa do app', () => {
    expect(chatThread).toContain(`'${S3_TEXT.proposal.stake}'`)
    expect(chatThread).toContain(`'${S3_TEXT.proposal.working}'`)
    expect(chatThread).toContain(`label: '${S3_TEXT.proposal.link}'`)
    expect(chatThread).toContain("'Pode fazer'")
    expect(agentPy).toContain('note = f"Li o site e guardei {added} {novas} no Cérebro.')
    expect(S3_TEXT.proposal.receipt).toBe('Li o site e guardei 5 informações novas no Cérebro')
  })

  it('o Cérebro: as camadas do catálogo, as origens da tela e a linha do que falta', () => {
    expect(catalogPy).toContain('"title": "Identidade"')
    expect(catalogPy).toContain('"title": "Financeiro"')
    expect(brainPage).toContain("[Globe, 'Do seu site']")
    expect(brainPage).toContain("'Você me contou no chat'")
    expect(brainPage).toContain(S3_TEXT.teach)
    expect(S3_TEXT.gap).toBe(gapLine({ label: 'o horário de sábado', question: '' }))
  })

  it('cinco informações novas do site (as do chat já estavam lá)', () => {
    const fromSite = [...S3_TEXT.identity, ...S3_TEXT.finance].filter((f) => f.origin === 'site')
    expect(fromSite).toHaveLength(5)
    expect(S3_TEXT.identity.find((f) => f.origin === 'chat')?.text).toBe('Atendemos de segunda a sexta, das 8h às 18h.')
    expect(increasing(S3_STEPS)).toBe(true)
  })
})

describe('S4 · Notas', () => {
  it('as frases da folha e do cartão do mês são as do app', () => {
    expect(documentSheet).toContain(`'${S4_TEXT.reading}'`)
    expect(documentSheet).toContain(`'${S4_TEXT.saved}' : '${S4_TEXT.review}'`)
    expect(documentReview).toContain(`'${S4_TEXT.save}'`)
    expect(documentReview).toContain(`'${S4_TEXT.dontSave}'`)
    expect(documentReview).toContain(`'${S4_TEXT.checkOk}'`)
    expect(documentReview).toContain(`'${S4_TEXT.nothingPending}'`)
    expect(documentReview).toContain("`Confira ${pending === 1 ? 'o campo marcado'")
    expect(S4_TEXT.pendingOne).toBe('Confira o campo marcado antes de eu guardar.')
    expect(documentReview).toContain("xml: 'Li o XML'")
    expect(documentReview).toContain("photo: 'Li a foto'")
    expect(documentsPy).toContain(`_UNSURE_DEFAULT = "${S4_TEXT.photo.flag}"`)
    expect(documentsMonth).toContain(`'${S4_TEXT.packing}' : '${S4_TEXT.download}'`)
    expect(documentsMonth).toContain(S4_TEXT.packageHint)
  })

  it('os resumos somam as notas, no formato do app', () => {
    const cents = [21240, 84250, 23000]
    const totals = [cents[0], cents[0] + cents[1], cents[0] + cents[1] + cents[2]]
    expect(S4_TEXT.summaries).toEqual([
      `1 guardada · ${formatMoney(totals[0])}`,
      `2 guardadas · ${formatMoney(totals[1])}`,
      `3 guardadas · ${formatMoney(totals[2])}`,
    ])
    expect(S4_TEXT.first.total).toBe(formatMoney(cents[0]))
    expect(S4_TEXT.xml.total).toBe(formatMoney(cents[1]))
    expect(S4_TEXT.photo.total).toBe(formatMoney(cents[2]))
  })

  it('nenhuma nota no futuro (a cena é depois do dia 12) e nenhum CNPJ ou nome de arquivo do pacote', () => {
    for (const day of [S4_TEXT.xml.date, S4_TEXT.photo.date, '3 nov']) expect(Number(day.split(' ')[0])).toBeLessThanOrEqual(13)
    const all = JSON.stringify(S4_TEXT)
    expect(all).not.toMatch(/\d{2}\.\d{3}\.\d{3}\/\d{4}-\d{2}/)
    expect(all).not.toMatch(/\.zip|notas-/)
    expect(increasing(S4_STEPS)).toBe(true)
  })

  it('o campo marcado precisa do ok antes de guardar (como no app): o "Está certo" vem antes do segundo guardar', () => {
    const at = (a: string) => S4_STEPS.find((s) => s.do === a)!.at
    expect(at('check')).toBeLessThan(at('savePhoto'))
    expect(at('photoRead') - at('photoDrop')).toBe(1400)
  })
})

describe('S5 · De olho', () => {
  const reminder = (remindAt: string): Reminder =>
    ({ title: S5_TEXT.bill.title, status: 'open', remindAt, dueAt: S2_TEXT.payable.due }) as unknown as Reminder

  it('o aviso da conta é o do servidor ("hoje às 9h" na sexta)', () => {
    expect(whenText(new Date(S2_TEXT.payable.due), FRIDAY_9H)).toBe('hoje às 9h')
    expect(S5_TEXT.bill.body).toBe(`Você me pediu para lembrar hoje às 9h. ${moneyText(35000)}.`)
    expect(remindersPy).toContain('f"Você me pediu para lembrar {when}."')
    expect(noticeFeed).toContain("'Conta a pagar'")
  })

  it('o aviso da proposta é o do vigia (watch.py)', () => {
    expect(watchPy).toContain(`"${S5_TEXT.proposal.title}"`)
    expect(watchPy).toContain('body = f"Na conversa “{thread.title}”, sugeri “{titles[0]}” e estou esperando o seu ok."')
    expect(S5_TEXT.proposal.body).toBe(
      'Na conversa “Horário de sábado”, sugeri “Anotar o horário de sábado” e estou esperando o seu ok.',
    )
    expect(watchPy).toContain(`"${S5_TEXT.proposal.action}"`)
  })

  it('"Feito" e os horários do "Adiar" são os do app naquela sexta, 9h', () => {
    expect(S5_TEXT.bill.done).toBe(doneReceipt({ ...reminder(S2_TEXT.payable.due), status: 'done' } as Reminder, FRIDAY_9H))
    const options = snoozeOptions(FRIDAY_9H)
    expect(options.map((o) => o.label)).toEqual(S5_TEXT.snooze.map((o) => o.label))
    for (const [i, option] of options.entries()) {
      // "Em 1 hora" volta em UTC; os outros, na hora de Brasília sem fuso.
      const until = /Z$|[+-]\d{2}:\d{2}$/.test(option.until) ? option.until : `${option.until}-03:00`
      expect(S5_TEXT.snooze[i].receipt).toBe(snoozeReceipt(reminder(until), FRIDAY_9H))
    }
    expect(increasing(S5_STEPS)).toBe(true)
  })
})

describe('S6 · Confiança', () => {
  it('o cartão N2 é o do app, para a camada Financeiro', () => {
    expect(actionCard).toContain("finance: 'Financeiro'")
    expect(actionCard).toContain("question: layer ? `Anotar em ${layer}?` : 'Anotar no Cérebro?'")
    expect(S6_TEXT.card.question).toBe('Anotar em Financeiro?')
    expect(actionCard).toContain(`'${S6_TEXT.card.stake}'`)
    expect(actionCard).toContain(`accept: '${S6_TEXT.card.accept}'`)
    expect(actionCard).toContain(S6_TEXT.card.dismiss)
    expect(actionCard).toContain(`'${S6_TEXT.saving}'`)
    expect(actionCard).toContain('Descartado')
    expect(S6_TEXT.receipt).toBe(`Anotei no Cérebro: ${S6_TEXT.card.detail}`)
    expect(increasing(S6_STEPS)).toBe(true)
  })
})

describe('os cartões do 02', () => {
  it('os recibos têm o formato do servidor e o dia da semana certo', () => {
    const [carla, antonio, rafa] = EXAMPLE_CARDS
    expect(carla.receipt).toBe(`Lembrete marcado: comprar esmalte · ${describeWhen(new Date('2026-11-12T09:00:00-03:00'), MONDAY)}`)
    expect(carla.receipt).toContain('qui., 12 nov, 9h')
    expect(antonio.receipt.startsWith('Anotei no Cérebro: ')).toBe(true)
    expect(rafa.receipt).toBe(
      `Lembrete marcado: cobrar a mensalidade do Lucas · ${describeWhen(new Date('2026-12-05T09:00:00-03:00'), MONDAY)}`,
    )
    expect(rafa.receipt).toContain('sáb., 5 dez, 9h')
  })
})
