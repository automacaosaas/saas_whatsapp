/**
 * As seções da página, na ordem (spec v2, D12). A página (`Site.tsx`), a navegação, o rodapé e os testes leem daqui:
 * mudar a ordem ou um rótulo é mudar só esta lista. Sem números: a v2 não numera as seções.
 */

export interface SiteSection {
  /** O id da âncora (`#acao`). O título da seção tem o id `<id>-titulo`. */
  readonly id: string
  /** O nome curto, em caixa normal (rótulos mono: o CSS põe em maiúsculas). */
  readonly label: string
}

export const SECTIONS = [
  { id: 'inicio', label: 'Início' },
  { id: 'acao', label: 'Em ação' },
  { id: 'orbita', label: 'O dia a dia' },
  { id: 'tudo', label: 'O que ela faz' },
  { id: 'cerebro', label: 'Cérebro' },
  { id: 'confianca', label: 'Confiança' },
  { id: 'planos', label: 'Planos' },
  { id: 'perguntas', label: 'Perguntas' },
  { id: 'comecar', label: 'Começar' },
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

/** O id do título de uma seção (`aria-labelledby`). */
export const titleId = (id: SectionId) => `${id}-titulo`

/** Os links da navegação de cima (a partir de 1200 px) e do rodapé, na ordem. */
export const NAV_LINKS = [
  { href: '#acao', label: 'Em ação' },
  { href: '#tudo', label: 'O que ela faz' },
  { href: '#planos', label: 'Planos' },
  { href: '#perguntas', label: 'Perguntas' },
] as const
