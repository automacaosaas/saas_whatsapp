/**
 * As classes do app dentro das molduras (docs/MIRA_SITE.md, seção 9.1), copiadas dos componentes de verdade
 * (ChatThread, ActionCard, NoticeFeed, PromptBox, DocumentsMonth, DocumentReview, Brain). As cores do tema do app
 * (`mira-*`) e as sombras `soft` e `float` vão como valores (`bg-[#2563EB]`), iguais aos do `tailwind.config.js`: a
 * réplica não depende de o site herdar o tema do app. Escritas por extenso: o Tailwind só gera o que lê inteiro.
 */

/** `shadow-soft` do app. */
export const SHADOW_SOFT = 'shadow-soft'
/** `shadow-float` do app. */
export const SHADOW_FLOAT = 'shadow-float'

/** O cinza do texto secundário do app (`mira.muted` do tailwind.config.js; 5,3:1 no branco). */
export const APP_MUTED = 'text-[#5B6B86]'

/** O balão do dono (ChatThread). */
export const OWNER_BUBBLE =
  'ml-auto max-w-[85%] whitespace-pre-wrap rounded-3xl rounded-br-lg bg-slate-100 px-4 py-2.5 text-[15px] leading-snug text-[#0B1530]'

/** O texto da resposta (ChatThread). */
export const AGENT_TEXT = 'whitespace-pre-wrap text-[15px] leading-relaxed text-slate-800'

/** Botão de texto dos recibos ("Desfazer", "Corrigir"), como no ActionCard. */
export const TEXT_BUTTON =
  'inline-flex min-h-11 items-center rounded-md font-medium text-[#2563EB] hover:underline disabled:pointer-events-none disabled:text-slate-400'

/** O destaque discreto do único botão de verdade de cada cena, no fim (o resto da réplica é desenho). */
// O texto vai para o azul de link (blueText): no fundo azul-claro, o azul do app fica abaixo de 4,5:1 (axe).
export const REAL_ACTION = 'rounded-full bg-[#2563EB]/[.07] px-2.5 !text-[#1D4ED8]'

/** O mesmo botão de texto quando é só desenho (sem alvo de toque: ninguém toca nele). */
export const TEXT_LOOK = 'inline-flex items-center font-medium text-[#2563EB]'

/** `btn-primary` do app (index.css). */
export const BTN_PRIMARY =
  'inline-flex items-center justify-center gap-2 rounded-full bg-[#0B1530] font-medium text-white transition duration-200 ease-mira hover:bg-[#2563EB] disabled:pointer-events-none disabled:bg-slate-200 disabled:text-slate-400'

/** `btn-secondary` do app (index.css). */
export const BTN_SECONDARY =
  'inline-flex items-center justify-center gap-2 rounded-full bg-white font-medium text-[#0B1530] ring-1 ring-slate-200 transition duration-200 ease-mira hover:text-[#2563EB] hover:ring-[#2563EB]/40 disabled:pointer-events-none disabled:text-slate-400'

/** O par de botões dos cartões (ActionCard e ChatThread): 44 px de altura. */
export const PILL_PRIMARY = `${BTN_PRIMARY} min-h-11 min-w-fit px-4 text-sm`
export const PILL_SECONDARY =
  'inline-flex min-h-11 min-w-fit items-center justify-center rounded-full px-4 text-sm font-medium text-slate-600 ring-1 ring-slate-200 transition-colors hover:bg-slate-100 hover:text-[#0B1530] disabled:pointer-events-none disabled:text-slate-400'

/** Cartão de aprovação (N2) e de proposta. */
export const DECISION_CARD = `overflow-hidden rounded-2xl bg-white ${SHADOW_SOFT} ring-1 ring-black/10`
export const DECISION_STRIPE = 'border-l-4 border-[#2563EB] bg-[#2563EB]/5 px-4 py-3'

/** O painel "está de olho" (NoticeFeed). */
export const NOTICE_PANEL = `w-full rounded-3xl bg-white/90 p-3 ${SHADOW_FLOAT} ring-1 ring-black/5 sm:p-4`

/** A caixa de escrever (PromptBox). */
export const COMPOSER = `relative w-full rounded-[28px] bg-white p-3 ${SHADOW_FLOAT} ring-1 ring-black/5`
