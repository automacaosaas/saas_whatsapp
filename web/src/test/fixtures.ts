import type { Carousel, Me, Notice, UsageMeter } from '../lib/types'

/**
 * A lua do mês como o servidor manda (GET /usage/meter): Pro em 37%, como o exemplo da especificação. Só a
 * porcentagem, as datas e o estado; nunca dinheiro.
 */
export function makeMeter(overrides: Partial<UsageMeter> = {}): UsageMeter {
  return {
    plan: 'pro',
    period: '2026-11',
    resetsOn: '2026-12-01',
    percent: 37,
    tiny: false,
    state: 'ok',
    economyReserve: null,
    parts: [
      { key: 'chat', percent: 29, tiny: false },
      { key: 'voice', percent: 3, tiny: false },
      { key: 'documents', percent: 4, tiny: false },
      { key: 'site', percent: 1, tiny: false },
    ],
    paused: [],
    carousels: null,
    fillsAround: null,
    siteRead: { firstIsFree: false, inPlan: true, percent: 5 },
    demo: false,
    ...overrides,
  }
}

export function makeMe(overrides: Partial<Me> = {}): Me {
  return {
    user: { name: 'Luiz Souza', email: 'luiz@exemplo.com' },
    company: { name: 'Clínica Sorriso', site: '' },
    plan: 'free',
    agentMode: 'demo',
    ai: { deep: 'Pensando a fundo', reply: 'Resposta rápida', fast: 'Vigia', creative: 'Criação' },
    canSwitchPlan: true,
    ...overrides,
  }
}

export function makeNotice(overrides: Partial<Notice> = {}): Notice {
  return {
    id: '1',
    kind: 'whatsapp_missing',
    severity: 'warning',
    title: 'Falta conectar o WhatsApp',
    body: 'Seu plano já inclui o WhatsApp: é por ele que eu atendo, confirmo horários e lembro seus clientes.',
    actionLabel: 'Conectar',
    actionHref: '/conexoes',
    createdAt: '2026-11-08T12:00:00+00:00',
    ...overrides,
  }
}

/** Um carrossel com uma lâmina de cada tipo. */
export function makeCarousel(overrides: Partial<Carousel> = {}): Carousel {
  return {
    id: 'car-1',
    title: 'Cuidados com o sorriso',
    topic: 'Dicas de cuidado com os dentes',
    goal: 'teach',
    style: 'mira',
    caption: 'Seu sorriso agradece! #saudebucal',
    slides: [
      { kind: 'cover', headline: 'Sorria sem medo', body: 'Três hábitos simples.', bullets: [], emoji: '😁' },
      { kind: 'content', headline: 'Escove com calma', body: 'Dois minutos fazem diferença.', bullets: [], emoji: null },
      { kind: 'list', headline: 'Todo dia', body: '', bullets: ['Fio dental', 'Água'], emoji: null },
      { kind: 'quote', headline: 'Prevenir é cuidar.', body: 'Equipe da clínica', bullets: [], emoji: null },
      { kind: 'cta', headline: 'Agende sua visita', body: 'Fale com a gente.', bullets: [], emoji: '📅' },
    ],
    createdAt: '2026-11-08T12:00:00+00:00',
    updatedAt: '2026-11-08T12:00:00+00:00',
    ...overrides,
  }
}

/** Rotas que a loja chama ao entrar (sessão e conta, cérebro, conexões, rotinas e chats). */
export function workspaceRoutes(me: Me = makeMe()) {
  return {
    'GET /api/session': { body: { me } },
    'GET /api/me': { body: me },
    'GET /api/brain': { body: { layers: [] } },
    'GET /api/connections': { body: { connectors: [] } },
    'GET /api/automations': { body: { automations: [] } },
    'GET /api/threads': { body: { threads: [] } },
  }
}
