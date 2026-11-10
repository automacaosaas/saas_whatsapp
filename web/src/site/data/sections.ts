/**
 * As seções da página, na ordem (docs/MIRA_SITE.md, seção 3). A navegação, os cabeçalhos ("01 · POR QUÊ"), o rodapé e
 * o fio do nexo leem daqui: mudar a ordem ou um rótulo é mudar só esta lista.
 */

export interface SiteSection {
  /** O id da âncora (`#por-que`). */
  readonly id: string
  /** O número do rótulo ("01"). */
  readonly n: string
  /** O nome no rótulo, em caixa normal (o CSS põe em maiúsculas). */
  readonly label: string
}

export const SECTIONS = [
  { id: 'por-que', n: '01', label: 'Por quê' },
  { id: 'para-quem', n: '02', label: 'Para quem' },
  { id: 'como-funciona', n: '03', label: 'Como funciona' },
  { id: 'numeros', n: '04', label: 'Números' },
  { id: 'conexoes', n: '05', label: 'Conexões' },
  { id: 'confianca', n: '06', label: 'Confiança' },
  { id: 'planos', n: '07', label: 'Planos' },
  { id: 'perguntas', n: '08', label: 'Perguntas' },
  { id: 'comecar', n: '09', label: 'Começar' },
] as const satisfies readonly SiteSection[]

export type SectionId = (typeof SECTIONS)[number]['id']

/** A âncora do herói e a do `<main>` (alvo do "Pular para o conteúdo"). */
export const HERO_ID = 'inicio'
export const MAIN_ID = 'conteudo'

export function sectionById(id: SectionId): SiteSection {
  const found = SECTIONS.find((s) => s.id === id)
  if (!found) throw new Error(`seção desconhecida: ${id}`)
  return found
}

/** "01 · Por quê" (o rótulo inteiro, em caixa normal). */
export function sectionLabel(id: SectionId): string {
  const s = sectionById(id)
  return `${s.n} · ${s.label}`
}

/** Os links da navegação de cima (a partir de 1200 px), na ordem do Antimetal: produto, preço, confiança, dúvidas. */
export const NAV_LINKS = [
  { href: '#como-funciona', label: 'Como funciona' },
  { href: '#planos', label: 'Planos' },
  { href: '#confianca', label: 'Segurança' },
  { href: '#perguntas', label: 'Perguntas' },
] as const
