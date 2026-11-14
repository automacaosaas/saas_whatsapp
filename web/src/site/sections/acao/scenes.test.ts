import { describe, expect, it } from 'vitest'
import { EMPRESAS, IDENTIDADE_IA, PESSOAS } from '../../data/cenario'
import { finalThreads } from './player'
import { DECLINE_LABEL, FIRST_SCENE, SCENES, SCENE_IDS, SCENE_LIST, cardOf, logLine, phoneCaption, phoneLabel, speakerOf } from './scenes'
import type { Scene, Step } from './scenes'

// As regras que todo roteiro segue (spec v2, 3.1) e as regras de texto da página (7.1) aplicadas às cenas.

const everyStep = (scene: Scene): Step[] => [...scene.historico, ...scene.entrada, ...scene.aceito, ...scene.recusado]

/** Tudo o que se lê num passo (o que aparece na tela). */
function textOf(step: Step): string {
  switch (step.kind) {
    case 'texto':
    case 'dia':
    case 'recibo':
      return step.text
    case 'arquivo':
      return step.name
    case 'pix':
      return `${step.payee} · Pix ${step.amount} Copiar código`
    case 'cartao':
      return `${step.question} ${step.detail} ${step.accept} ${DECLINE_LABEL}`
  }
}

const isBubble = (step: Step) => step.kind === 'texto' || step.kind === 'arquivo' || step.kind === 'pix'
/** O peso de um passo na conversa do cliente: as letras de um texto; um objeto conta 60; o dia não conta. */
const weight = (step: Step) => (step.kind === 'texto' ? step.text.length : step.kind === 'dia' ? 0 : 60)

const WEEKDAYS: [RegExp, string][] = [
  [/segunda|\bseg\./i, 'segunda'],
  [/terça|\bter\./i, 'terça'],
  [/quarta|\bqua\./i, 'quarta'],
  [/quinta|\bqui\./i, 'quinta'],
  [/sexta|\bsex\./i, 'sexta'],
  [/sábado|\bsáb\./i, 'sábado'],
  [/domingo|\bdom\./i, 'domingo'],
]
const TOMORROW = /(^|[^\p{L}])amanhã/iu

describe('as cinco situações', () => {
  it('estão na ordem do seletor, com os nomes da especificação; a primeira é a do HTML do servidor', () => {
    expect(SCENE_IDS).toEqual(['horario', 'pix', 'nota', 'lembrete', 'sumiu'])
    expect(SCENE_LIST.map((scene) => scene.pick)).toEqual(['Cliente pede horário', 'Cobrança no Pix', 'Chegou uma nota fiscal', 'Lembrete do dia', 'Cliente sumiu'])
    expect(SCENE_LIST.map((scene) => scene.id)).toEqual([...SCENE_IDS])
    expect(FIRST_SCENE).toBe('horario')
    for (const id of SCENE_IDS) expect(SCENES[id].id).toBe(id)
  })

  it('usam as empresas e as pessoas de data/cenario.ts, com a hora e o rótulo de cada celular', () => {
    expect(SCENE_LIST.map((scene) => scene.empresa.nome)).toEqual(['Studio Bela', 'Doce Maria', 'Cantina da Praça', 'Clínica Sorriso', 'Pet da Vila'])
    expect(SCENE_LIST.map((scene) => scene.empresa)).toEqual([EMPRESAS.studioBela, EMPRESAS.doceMaria, EMPRESAS.cantinaDaPraca, EMPRESAS.clinicaSorriso, EMPRESAS.petDaVila])
    expect(SCENE_LIST.map((scene) => [phoneCaption(scene, 'cliente'), phoneCaption(scene, 'dono')])).toEqual([
      ['Celular da Marina', 'Seu celular'],
      ['Celular da Juliana', 'Seu celular'],
      ['Celular do fornecedor', 'Seu celular'],
      ['Celular do Carlos', 'Seu celular'],
      ['Celular da Renata', 'Seu celular'],
    ])
    expect(SCENE_LIST.map((scene) => [scene.horas.cliente, scene.horas.dono])).toEqual([
      ['10:02', '10:03'],
      ['16:20', '16:21'],
      ['8:40', '8:41'],
      ['8:01', '8:00'],
      ['11:16', '11:15'],
    ])
    expect(phoneLabel(SCENES.horario, 'cliente')).toBe('Celular da Marina: conversa com o Studio Bela')
    expect(phoneLabel(SCENES.pix, 'cliente')).toBe('Celular da Juliana: conversa com a Doce Maria')
    expect(phoneLabel(SCENES.nota, 'cliente')).toBe('Celular do fornecedor: conversa com a Cantina da Praça')
    for (const scene of SCENE_LIST) expect(phoneLabel(scene, 'dono')).toBe('Seu celular: app da Luvela')
    // O botão do baralho: "Cliente", ou "Fornecedor" na cena da nota.
    expect(SCENE_LIST.map((scene) => scene.outro.papel)).toEqual(['Cliente', 'Cliente', 'Fornecedor', 'Cliente', 'Cliente'])
  })

  it('os ids dos passos não se repetem na página', () => {
    const ids = SCENE_LIST.flatMap((scene) => everyStep(scene).map((step) => step.id))
    expect(new Set(ids).size).toBe(ids.length)
    for (const scene of SCENE_LIST) for (const step of everyStep(scene)) expect(step.id.startsWith(`${scene.id}-`), step.id).toBe(true)
  })
})

describe.each(SCENE_LIST.map((scene) => [scene.id, scene] as const))('roteiro "%s"', (_id, scene) => {
  const card = cardOf(scene)

  it('tem um cartão só, no celular do dono, e a entrada termina nele em menos de 5 s', () => {
    expect(everyStep(scene).filter((step) => step.kind === 'cartao')).toEqual([card])
    expect(scene.entrada[scene.entrada.length - 1]).toBe(card)
    expect(card.phone).toBe('dono')
    expect(card.at).toBeLessThan(5000)
    expect(card.at).toBeGreaterThan(0)
    expect(['Marcar', 'Enviar']).toContain(card.accept)
    expect(card.question.endsWith('?')).toBe(true)
    expect(card.question.startsWith(card.accept)).toBe(true)
  })

  it('cada trecho anda para a frente; só a Luvela digita, e os pontinhos nunca começam antes da mensagem anterior', () => {
    for (const steps of [scene.entrada, scene.aceito, scene.recusado]) {
      expect(steps.length).toBeGreaterThan(0)
      let previous = 0
      for (const step of steps) {
        expect(step.at, step.id).toBeGreaterThan(previous)
        if (step.typing !== undefined) {
          expect(step.kind === 'texto' && step.who === 'luvela', step.id).toBe(true)
          expect(step.typing, step.id).toBeGreaterThanOrEqual(400)
          expect(step.typing, step.id).toBeLessThanOrEqual(700)
          expect(step.at - step.typing, step.id).toBeGreaterThanOrEqual(previous)
        }
        previous = step.at
      }
    }
    // O histórico já está na conversa do cliente desde o primeiro quadro.
    for (const step of scene.historico) {
      expect(step.at).toBe(0)
      expect(step.phone).toBe('cliente')
    }
  })

  it('a primeira mensagem da Luvela para quem fala com a empresa diz "assistente virtual (IA)" e o nome da empresa', () => {
    for (const after of [scene.aceito, scene.recusado]) {
      const first = [...scene.entrada, ...after].find((step) => step.phone === 'cliente' && step.kind !== 'dia' && step.who === 'luvela')
      if (!first) continue
      expect(first.kind).toBe('texto')
      expect(textOf(first)).toContain(IDENTIDADE_IA)
      expect(textOf(first)).toContain('Sou a Luvela')
      expect(textOf(first)).toContain(scene.empresa.nome)
    }
    // No caminho do "sim" ela sempre fala com a outra pessoa (ou já tinha falado na entrada).
    expect(finalThreads(scene).cliente.some((step) => step.kind === 'texto' && step.who === 'luvela' && step.text.includes(IDENTIDADE_IA))).toBe(true)
    // Ninguém a apresenta como gente: sem "atendente", sem nome de pessoa para ela.
    for (const step of everyStep(scene)) expect(textOf(step)).not.toMatch(/atendente|secretária|funcionária/i)
  })

  it('a conversa do cliente terminada cabe no celular: até cinco balões e 240 letras (um objeto conta 60)', () => {
    const thread = finalThreads(scene).cliente
    expect(thread.filter(isBubble).length).toBeLessThanOrEqual(5)
    expect(thread.reduce((sum, step) => sum + weight(step), 0)).toBeLessThanOrEqual(240)
    expect(thread.filter((step) => step.kind === 'dia').length).toBeLessThanOrEqual(2)
    // No caminho do "não" a conversa é mais curta em balões; a folga de letras é a mesma, com uma linha a mais.
    const declined = [...scene.historico, ...scene.entrada, ...scene.recusado].filter((step) => step.phone === 'cliente')
    expect(declined.filter(isBubble).length).toBeLessThanOrEqual(5)
    expect(declined.reduce((sum, step) => sum + weight(step), 0)).toBeLessThanOrEqual(260)
  })

  it('depois do "sim" vem o recibo no lugar do cartão; depois do "não", a Luvela diz que não fez', () => {
    const [receipt] = scene.aceito
    expect(receipt.kind).toBe('recibo')
    expect(receipt.phone).toBe('dono')
    expect(receipt.at).toBe(250)
    const [refusal] = scene.recusado
    expect(refusal.kind).toBe('texto')
    expect(refusal.phone).toBe('dono')
    expect(refusal.at).toBe(250)
    expect(textOf(refusal)).toMatch(/^Combinado, não (marquei|enviei)/)
    // Sem o ok, nada é feito: nenhum recibo no caminho do "não".
    expect(scene.recusado.some((step) => step.kind === 'recibo' || step.kind === 'pix')).toBe(false)
    // Recibos e cartão só existem no app do dono.
    for (const step of everyStep(scene)) if (step.kind === 'recibo' || step.kind === 'cartao') expect(step.phone).toBe('dono')
    // No celular do dono só a Luvela fala (o dono confirma com um toque).
    for (const step of everyStep(scene)) if (step.phone === 'dono' && step.kind === 'texto') expect(step.who).toBe('luvela')
  })

  it('sem emoji, sem "✓", sem palavra de estado ou de exemplo, sem porcentagem, sempre no presente', () => {
    for (const step of everyStep(scene)) {
      const text = `${textOf(step)} ${logLine(scene, step) ?? ''}`
      expect(text, step.id).not.toMatch(/\p{Extended_Pictographic}/u)
      expect(text, step.id).not.toMatch(/[✓✔☑]/)
      expect(text, step.id).not.toMatch(/em breve|em teste|exemplo|simulaç|demonstraç|\bMira\b|\d\s?%/i)
      expect(text, step.id).not.toMatch(/(^|[^\p{L}])(vou|vai|vamos|irá|irei|enviarei|marcarei|avisarei|lembrarei)([^\p{L}]|$)/iu)
    }
  })

  it('os dias da semana batem com "amanhã"', () => {
    const steps = [...scene.entrada, ...scene.aceito, ...scene.recusado]
    const saysTomorrow = steps.some((step) => TOMORROW.test(textOf(step)))
    expect(saysTomorrow, 'quem fala em amanhã declara o dia').toBe(scene.amanha !== undefined)
    if (!scene.amanha) return
    for (const step of steps) {
      for (const [pattern, day] of WEEKDAYS) {
        if (pattern.test(textOf(step))) expect(day, `${step.id}: "${textOf(step)}"`).toBe(scene.amanha)
      }
    }
  })
})

describe('os textos, como na especificação', () => {
  it('a cena do horário terminada (o HTML do servidor)', () => {
    const { cliente, dono } = finalThreads(SCENES.horario)
    expect(cliente.map(textOf)).toEqual([
      'Oi! Tem horário amanhã à tarde pra corte?',
      'Oi, Marina! Sou a Luvela, assistente virtual (IA) do Studio Bela. Amanhã tem 14h ou 16h30. Qual prefere?',
      '14h, por favor.',
      'Só um instante, já confirmo.',
      'Prontinho, Marina! Sexta, às 14h. Até lá!',
    ])
    expect(dono.map(textOf)).toEqual(['A Marina quer corte amanhã, às 14h. O horário está livre.', 'Horário marcado: Marina, sex., 14h', 'Avisei a Marina. Já está na sua agenda.'])
  })

  it('os cinco cartões e os cinco recibos', () => {
    expect(SCENE_LIST.map((scene) => [cardOf(scene).question, cardOf(scene).detail, cardOf(scene).accept])).toEqual([
      ['Marcar este horário?', 'Marina · corte · sex., 14h', 'Marcar'],
      ['Enviar esta cobrança?', 'Pix · R$ 180,00 · Juliana', 'Enviar'],
      ['Marcar esta conta a pagar?', 'Hortifruti Bom Dia · R$ 486,90 · vence 20 nov', 'Marcar'],
      ['Enviar os lembretes?', '5 pacientes · consultas de quinta', 'Enviar'],
      ['Enviar esta mensagem?', '“Faz um tempinho que o Thor não vem para o banho. Quer um horário esta semana?”', 'Enviar'],
    ])
    expect(SCENE_LIST.map((scene) => textOf(scene.aceito[0]))).toEqual([
      'Horário marcado: Marina, sex., 14h',
      'Cobrança enviada: R$ 180,00 · Juliana',
      'Conta a pagar marcada: R$ 486,90 · 20 nov',
      '5 lembretes enviados',
      'Mensagem enviada para a Renata',
    ])
    expect(DECLINE_LABEL).toBe('Agora não')
  })

  it('as outras conversas terminadas, celular por celular', () => {
    expect(finalThreads(SCENES.pix).cliente.map((step) => step.kind)).toEqual(['texto', 'texto', 'pix', 'texto', 'texto'])
    expect(finalThreads(SCENES.pix).dono.map(textOf)).toEqual([
      'A Juliana pediu o Pix do bolo de sábado. No pedido: R$ 180,00.',
      'Cobrança enviada: R$ 180,00 · Juliana',
      'Pix recebido: R$ 180,00 · Juliana',
    ])
    expect(finalThreads(SCENES.nota).cliente.map(textOf)).toEqual([
      'Bom dia! Segue a nota da entrega de hoje.',
      'NF-e 4821.pdf',
      'Recebi, obrigada! Sou a Luvela, assistente virtual (IA) da Cantina da Praça. Já está com o responsável.',
    ])
    expect(finalThreads(SCENES.nota).dono.map(textOf)).toEqual([
      'Chegou uma nota do Hortifruti Bom Dia: R$ 486,90, vence dia 20.',
      'Conta a pagar marcada: R$ 486,90 · 20 nov',
      'Guardei a nota no pacote do contador. Na véspera eu te lembro.',
    ])
    expect(finalThreads(SCENES.lembrete).cliente.map(textOf)).toEqual([
      'Segunda',
      'Quinta às 10h está ótimo. Obrigado!',
      'Hoje',
      'Oi, Carlos! Sou a Luvela, assistente virtual (IA) da Clínica Sorriso. Sua limpeza é amanhã, às 10h. Posso confirmar?',
      'Confirmado!',
      'Combinado. Até amanhã, Carlos!',
    ])
    expect(finalThreads(SCENES.sumiu).cliente.map(textOf)).toEqual([
      'Há 6 semanas',
      `O ${PESSOAS.thor.nome} amou o banho. Obrigada!`,
      'Hoje',
      'Oi, Renata! Sou a Luvela, assistente virtual (IA) do Pet da Vila. Faz um tempinho que o Thor não vem para o banho. Quer um horário esta semana?',
      'Oi! Quero sim. Tem sábado de manhã?',
    ])
    expect(finalThreads(SCENES.sumiu).dono.map(textOf)).toEqual([
      'A Renata trazia o Thor todo mês e não aparece há 6 semanas. Mando um oi?',
      'Mensagem enviada para a Renata',
      'A Renata respondeu: quer sábado de manhã. Já vejo o horário com ela.',
    ])
  })
})

describe('o que o leitor de tela ouve', () => {
  const { horario, nota, pix, lembrete } = SCENES

  it('cada item da conversa começa com quem fala', () => {
    expect(horario.entrada.map((step) => speakerOf(horario, step))).toEqual(['Marina', 'Luvela', 'Marina', 'Luvela', 'Luvela', 'Luvela pede o seu ok'])
    expect(speakerOf(horario, horario.aceito[0])).toBe('Recibo')
    expect(speakerOf(nota, nota.entrada[0])).toBe('Fornecedor')
    expect(speakerOf(lembrete, lembrete.historico[0])).toBe('Dia')
  })

  it('o registro diz quem falou com quem, o cartão com os botões e o recibo sem abreviação', () => {
    expect(horario.entrada.map((step) => logLine(horario, step))).toEqual([
      'Marina: Oi! Tem horário amanhã à tarde pra corte?',
      'Luvela para Marina: Oi, Marina! Sou a Luvela, assistente virtual (IA) do Studio Bela. Amanhã tem 14h ou 16h30. Qual prefere?',
      'Marina: 14h, por favor.',
      'Luvela para Marina: Só um instante, já confirmo.',
      'Luvela para você: A Marina quer corte amanhã, às 14h. O horário está livre.',
      'Cartão para você: Marcar este horário? Marina, corte, sexta, 14h. Botões Marcar e Agora não.',
    ])
    expect(logLine(horario, horario.aceito[0])).toBe('Recibo: horário marcado: Marina, sexta, 14h.')
    expect(logLine(nota, nota.entrada[1])).toBe('Fornecedor: arquivo NF-e 4821.pdf.')
    expect(logLine(nota, nota.entrada[2])).toMatch(/^Luvela para o fornecedor: Recebi, obrigada!/)
    expect(logLine(pix, pix.aceito[1])).toBe('Luvela para Juliana: cobrança no Pix, R$ 180,00, para Doce Maria, com o código para copiar.')
    // O dia no meio da conversa não é dito.
    expect(logLine(lembrete, lembrete.aceito[1])).toBeNull()
  })
})
