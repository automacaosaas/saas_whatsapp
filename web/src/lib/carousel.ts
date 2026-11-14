import type { CarouselGoal, CarouselStyle, Slide } from './types'

// Limites de POST/PATCH /carousels (o servidor confere de novo).
export const TOPIC_MIN = 3
export const TOPIC_MAX = 300
export const SLIDES_MIN = 3
export const SLIDES_MAX = 10
export const SLIDES_DEFAULT = 7
export const HEADLINE_MAX = 120
export const BODY_MAX = 400
export const BULLET_MAX = 120
export const CAPTION_MAX = 2200

export const goals: { id: CarouselGoal; label: string }[] = [
  { id: 'sell', label: 'Vender' },
  { id: 'teach', label: 'Ensinar' },
  { id: 'engage', label: 'Engajar' },
]

export const styles: { id: CarouselStyle; label: string; swatch: string }[] = [
  { id: 'mira', label: 'Luar', swatch: 'bg-luvela-luar ring-1 ring-inset ring-black/10' },
  { id: 'light', label: 'Claro', swatch: 'bg-white ring-1 ring-inset ring-slate-300' },
  { id: 'night', label: 'Noite', swatch: 'bg-mira-ink' },
]

/** Carrossel de exemplo da tela Criar para quem ainda não tem o Studio. */
export const sampleCarousel: { company: string; title: string; slides: Slide[] } = {
  company: 'Clínica Sorriso',
  title: 'Exemplo: 5 dicas para cuidar do sorriso',
  slides: [
    {
      kind: 'cover',
      headline: '5 dicas para cuidar do seu sorriso',
      body: 'Pequenos hábitos que fazem diferença todo dia.',
      bullets: [],
      emoji: '😁',
    },
    {
      kind: 'content',
      headline: 'Escove por 2 minutos',
      body: 'Com calma e movimentos suaves, depois de cada refeição.',
      bullets: [],
      emoji: '🪥',
    },
    {
      kind: 'list',
      headline: 'Não esqueça de',
      body: '',
      bullets: ['Passar o fio dental todo dia', 'Trocar a escova a cada 3 meses', 'Beber bastante água'],
      emoji: null,
    },
    {
      kind: 'quote',
      headline: 'Sorriso bem cuidado é sorriso que dura a vida toda.',
      body: 'Equipe Clínica Sorriso',
      bullets: [],
      emoji: null,
    },
    {
      kind: 'cta',
      headline: 'Agende sua avaliação',
      body: 'Chame a gente no WhatsApp. O link está na bio.',
      bullets: [],
      emoji: '📅',
    },
  ],
}

/** Nome de arquivo a partir do título: sem acentos, em minúsculas, com hífens. */
export function fileSlug(title: string): string {
  const slug = title
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48)
    .replace(/-+$/, '')
  return slug || 'carrossel'
}
