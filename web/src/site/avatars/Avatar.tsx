import type { PersonaId } from '../data/personas'
import { personaSvg, svgDataUri } from './svg'

/**
 * Retrato desenhado de uma pessoa fictícia dos exemplos (docs/MIRA_SITE.md, seção 8). Uma imagem decorativa
 * (`alt=""`): quem usa escreve o nome e o "exemplo" ao lado. Uma imagem `data:` por pessoa, calculada uma vez: um nó só
 * na página, sem ids repetidos e igual no servidor e no navegador.
 */

export type AvatarSize = 24 | 28 | 40

const SOURCES = new Map<PersonaId, string>()

function sourceOf(persona: PersonaId): string {
  let src = SOURCES.get(persona)
  if (!src) {
    src = svgDataUri(personaSvg(persona))
    SOURCES.set(persona, src)
  }
  return src
}

export function PersonaAvatar({ persona, size }: { persona: PersonaId; size: AvatarSize }) {
  return (
    <img
      src={sourceOf(persona)}
      alt=""
      width={size}
      height={size}
      decoding="async"
      data-avatar={persona}
      className="shrink-0 rounded-full"
    />
  )
}
