import { BRAND, COLORS, SITE_MODE, fill } from '../../brand'
import type { SiteMode } from '../../brand'
import { LOCKUP, WORDMARK } from '../../ui/brandSvg'
import { FOOTER_COPY, footerLinks } from './links'
import { DOTS_ID, NAME_DOTS, NAME_ID, NAME_OFFSET } from './name'

const LOGO_HEIGHT = 30

/**
 * Rodapé (spec v2, 2.10), sobre `canvas-fundo`: a assinatura em uma cor (o arquivo desenhado, nunca o nome digitado),
 * a frase, os links numa fileira (com os da conta só no build do app), a linha legal e o nome gigante de pontos,
 * cortado embaixo. Sem luz, sem movimento.
 */
export function Rodape({ mode = SITE_MODE }: { mode?: SiteMode }) {
  const [width, height] = LOCKUP.box
  const symbol = LOCKUP.paths.slice(0, -1)
  const name = LOCKUP.paths[LOCKUP.paths.length - 1]
  const { privacyUrl, termsUrl } = BRAND.legal
  return (
    <footer className="overflow-hidden bg-canvas-fundo text-noite">
      <div className="wrap flex flex-col gap-6 pb-2 pt-14 md:pt-20">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:gap-6">
          <svg
            width={Math.round((LOGO_HEIGHT * width * 100) / height) / 100}
            height={LOGO_HEIGHT}
            viewBox={`0 0 ${width} ${height}`}
            fill={COLORS.noite}
            role="img"
            aria-label={BRAND.name}
            focusable="false"
            data-logo="lockup"
          >
            {symbol.map((d, index) => (
              <path key={index} d={d} />
            ))}
            <path id={NAME_ID} d={name} />
          </svg>
          <p className="m-0 text-[15px] text-apagado">{FOOTER_COPY.tagline}</p>
        </div>
        <nav aria-label="Rodapé">
          <ul className="-mx-2 m-0 flex list-none flex-wrap gap-x-1 p-0">
            {footerLinks(mode).map((link) => (
              <li key={link.label}>
                <a href={link.href} className="lv-link" data-handoff={link.handoff}>
                  {link.label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <p className="t-mono flex flex-wrap gap-x-4 gap-y-1 text-apagado">
          <span>{fill(FOOTER_COPY.rights)}</span>
          <span>{fill(FOOTER_COPY.disclaimer)}</span>
          {privacyUrl ? (
            <a href={privacyUrl} className="underline underline-offset-4">
              {FOOTER_COPY.privacy}
            </a>
          ) : null}
          {termsUrl ? (
            <a href={termsUrl} className="underline underline-offset-4">
              {FOOTER_COPY.terms}
            </a>
          ) : null}
        </p>
      </div>
      <div className="wrap" aria-hidden="true">
        <svg viewBox={`${NAME_OFFSET} 0 ${WORDMARK.box[0]} ${WORDMARK.box[1]}`} className="-mb-[13%] mt-2 block h-auto w-full" focusable="false" data-footer-name="">
          <defs>
            <pattern id={DOTS_ID} width={NAME_DOTS.step} height={NAME_DOTS.step} patternUnits="userSpaceOnUse">
              <circle cx={NAME_DOTS.step / 2} cy={NAME_DOTS.step / 2} r={NAME_DOTS.r} fill={COLORS.noite} />
            </pattern>
          </defs>
          <use href={`#${NAME_ID}`} fill={`url(#${DOTS_ID})`} />
        </svg>
      </div>
    </footer>
  )
}
