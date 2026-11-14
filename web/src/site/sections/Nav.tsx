import { SITE_MODE, fill } from '../brand'
import type { SiteMode } from '../brand'
import { HERO_ID, NAV_LINKS } from '../data/sections'
import { MainCta } from '../ui/MainCta'
import { SiteLogo } from '../ui/SiteLogo'

/**
 * A navegação em pílulas fixas (spec v2, 2.1). Estática: HTML do servidor, `<a>` comuns.
 *
 * - 1200 px ou mais: a pílula dos links à esquerda, a do logo no centro e, à direita, "Entrar" + "Criar conta grátis";
 * - 768 a 1199: o logo à esquerda e a conta à direita (os links estão no rodapé; a página é uma só);
 * - celular: o logo (abaixo de 360 px, só o símbolo) e a conta; abaixo de 480 px o botão diz "Criar conta".
 *
 * Na vitrine não existe a pílula da direita, em nenhuma largura. O logo é o arquivo desenhado, todo em noite: a
 * navegação não tem luz. Cada alvo tem 44 px de altura (a pílula tem 48).
 */
export function Nav({ mode = SITE_MODE }: { mode?: SiteMode }) {
  return (
    <header className="nav">
      <nav aria-label="Principal" className="nav__row">
        <ul className="nav__pill nav__links">
          {NAV_LINKS.map((link) => (
            <li key={link.href}>
              <a href={link.href} className="nav__link">
                {link.label}
              </a>
            </li>
          ))}
        </ul>
        <a href={`#${HERO_ID}`} aria-label={fill('{nome}, início')} className="nav__pill nav__logo">
          <SiteLogo variant="lockup-small" tone="noite" height={22} className="nav__logo-lockup" />
          <SiteLogo variant="symbol-small" tone="noite" height={22} className="nav__logo-symbol" />
        </a>
        {mode === 'app' ? (
          <div className="nav__pill nav__conta">
            <MainCta place="nav" mode={mode} />
          </div>
        ) : (
          // Na grade de três colunas (≥ 1200 px) o logo continua no centro.
          <span className="nav__vazio" aria-hidden="true" />
        )}
      </nav>
    </header>
  )
}
