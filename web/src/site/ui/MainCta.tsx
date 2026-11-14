import { BRAND, SITE_MODE } from '../brand'
import type { SiteMode } from '../brand'
import { Pill } from './Pill'
import { cx } from './tokens'

export type CtaPlace = 'hero' | 'nav' | 'planos' | 'comecar'

export interface MainCtaProps {
  /** Onde a ação aparece: decide a cor do botão e o que a vitrine mostra. */
  place: CtaPlace
  /** O build (padrão: `SITE_MODE`). Os testes renderizam os dois. */
  mode?: SiteMode
  className?: string
}

/** O texto dos dois builds, num lugar só. "Abre em breve" é o único estado escrito na página. */
export const CTA_COPY = {
  signUp: 'Criar conta grátis',
  signUpShort: 'Criar conta',
  signIn: 'Entrar',
  status: 'Abre em breve',
  watch: 'Ver a Luvela em ação',
  watchHref: '#acao',
} as const

/**
 * A ação principal da página, e o único lugar que sabe o estado do lançamento (spec v2, 4.5 e 6.2).
 *
 * Build do app:
 * - `hero`    → o botão luar "Criar conta grátis" (o brilho corre a borda dele: classe `lv-glint`);
 * - `nav`     → "Entrar" + "Criar conta grátis" (abaixo de 480 px: "Criar conta");
 * - `planos`  → o botão noite "Criar conta grátis";
 * - `comecar` → o botão noite "Criar conta grátis" + o link "Entrar".
 * Os links da conta levam `data-handoff` (o texto da caixa do "Começar" vai junto: sections/comecar/chatClient.ts).
 *
 * Vitrine:
 * - `hero` e `comecar` → a pílula de estado "Abre em breve" (não é link nem botão) + o link "Ver a Luvela em ação";
 * - `nav` e `planos`   → nada.
 *
 * A caixa tem 52 px de altura nos dois builds (44 na navegação): trocar de build não mexe no layout.
 */
export function MainCta({ place, mode = SITE_MODE, className }: MainCtaProps) {
  if (mode === 'vitrine') {
    if (place === 'nav' || place === 'planos') return null
    return (
      <div className={cx('lv-cta', className)} data-cta={place} data-cta-mode="vitrine">
        <Pill tone="estado" size="lg" data-status="">
          {CTA_COPY.status}
        </Pill>
        <a className="lv-link" href={CTA_COPY.watchHref}>
          {CTA_COPY.watch}
        </a>
      </div>
    )
  }

  if (place === 'nav') {
    return (
      <div className={cx('lv-cta lv-cta--nav', className)} data-cta="nav" data-cta-mode="app">
        <a className="lv-link" href={BRAND.links.signIn} data-handoff="entrar">
          {CTA_COPY.signIn}
        </a>
        <Pill as="a" tone="noite" href={BRAND.links.signUp} data-handoff="criar-conta">
          <span className="nav__longo">{CTA_COPY.signUp}</span>
          <span className="nav__curto">{CTA_COPY.signUpShort}</span>
        </Pill>
      </div>
    )
  }

  return (
    <div className={cx('lv-cta', className)} data-cta={place} data-cta-mode="app">
      <Pill
        as="a"
        tone={place === 'hero' ? 'luar' : 'noite'}
        size="lg"
        href={BRAND.links.signUp}
        data-handoff="criar-conta"
        className="lv-glint"
      >
        {CTA_COPY.signUp}
      </Pill>
      {place === 'comecar' ? (
        <a className="lv-link" href={BRAND.links.signIn} data-handoff="entrar">
          {CTA_COPY.signIn}
        </a>
      ) : null}
    </div>
  )
}
