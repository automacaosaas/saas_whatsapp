import { describe, expect, it } from 'vitest'
import { EYE_GRADIENT, ROBOT_COLORS } from '../../../components/robot/geometry'
import { COLORS } from '../../brand'
import { AVATAR_PALETTE } from '../../data/personas'

// As cores das seções, das cenas e dos retratos são escritas como valores do Tailwind (`bg-[#E8E7E1]`): este teste
// garante que nenhuma cor solta entrou. Toda cor escrita tem de ser um token de brand.ts, da paleta do app (dentro das
// molduras), do robô ou dos retratos.

const sources = import.meta.glob(['../../sections/**/*.{ts,tsx}', '../../mock/**/*.{ts,tsx}', '../../avatars/**/*.{ts,tsx}', '../../metrics.ts', '!../../**/*.test.{ts,tsx}'], {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>

/** A paleta do app (tailwind.config.js) e as cores que os componentes do app usam nas peças copiadas. */
const APP = ['#2563EB', '#38BDF8', '#14B8A6', '#10B981', '#A3E635', '#0B1530', '#F5F8FC', '#FFFFFF', '#5B6B86']
/** O degradê escuro do microfone gravando (PromptBox): azul, verde-água e verde fundos. */
const PROMPT_MIC = ['#1D4ED8', '#0F766E', '#047857']

const allowed = new Set(
  [
    ...Object.values(COLORS),
    ...APP,
    ...PROMPT_MIC,
    ...Object.values(ROBOT_COLORS).flat(),
    ...EYE_GRADIENT.map(([, color]) => color),
    ...Object.values(AVATAR_PALETTE.backgrounds),
    ...AVATAR_PALETTE.skins,
    ...AVATAR_PALETTE.hairs,
    ...AVATAR_PALETTE.clothes,
    '#1F1A17',
  ].map((c) => c.toUpperCase()),
)

describe('as cores escritas nas seções', () => {
  it('lê os arquivos', () => {
    expect(Object.keys(sources).length).toBeGreaterThan(20)
  })

  it('toda cor é um token conhecido', () => {
    const stray: string[] = []
    for (const [file, text] of Object.entries(sources)) {
      for (const match of text.matchAll(/#[0-9A-Fa-f]{6}\b/g)) {
        if (!allowed.has(match[0].toUpperCase())) stray.push(`${file}: ${match[0]}`)
      }
    }
    expect(stray).toEqual([])
  })

  it('nenhuma classe de cor depende de um nome de token que pode mudar (só valores ou a paleta do Tailwind)', () => {
    const named: string[] = []
    for (const [file, text] of Object.entries(sources)) {
      for (const match of text.matchAll(/\b(?:bg|text|border|ring|from|to)-(?:mira|site)-[a-z-]+/g)) named.push(`${file}: ${match[0]}`)
    }
    expect(named).toEqual([])
  })
})
