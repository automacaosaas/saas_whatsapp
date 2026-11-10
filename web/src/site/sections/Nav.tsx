import { BRAND, fill } from '../brand'
import { HERO_ID, NAV_LINKS } from '../data/sections'
import { SiteLogo } from '../ui/SiteLogo'
import { PILL_SHADOW } from './kit/tw'

/**
 * Navegação em pílulas fixas (docs/MIRA_SITE.md, seção 4.1), como as três pílulas do Antimetal. Estática (não
 * hidrata): HTML do servidor, `<a>` comuns.
 *
 * - 1200 px ou mais: a pílula dos links à esquerda, a do logo no centro ("{nome}, início") e, à direita, "Entrar" +
 *   "Criar conta grátis";
 * - 768 a 1199: o logo à esquerda e as duas da conta à direita (os links estão no rodapé; a página é uma só);
 * - celular: o logo (só o símbolo abaixo de 360 px) + "Entrar" e "Criar conta".
 *
 * Cada alvo tem 44 px de altura (a pílula tem 48, com 2 px de respiro). Os dois links da conta levam `data-handoff`:
 * com texto na caixa do chat, o texto vai junto (sections/comecar/chatClient.ts).
 */

/** A pílula `paper` a 85% com desfoque (sem suporte ao desfoque, `paper` cheio). */
const BAR = `pointer-events-auto flex h-12 items-center rounded-full bg-[#F2F1EC]/85 p-0.5 ring-1 ring-[#0B1530]/[.06] backdrop-blur-[12px] supports-[not(backdrop-filter:blur(1px))]:bg-[#F2F1EC] ${PILL_SHADOW}`

const LINK =
  'inline-flex min-h-11 items-center rounded-full px-3.5 text-[14px] font-medium leading-none text-[#26282E] transition-colors duration-200 ease-mira hover:bg-white/70 hover:text-[#0B1530]'

export function Nav() {
  return (
    <header className="pointer-events-none fixed inset-x-0 top-3 z-50 px-4 md:top-4 md:px-8 min-[1200px]:top-5 xl:px-10">
      <nav
        aria-label="Principal"
        className="mx-auto flex w-full max-w-[1200px] items-center justify-between gap-2 min-[1200px]:grid min-[1200px]:grid-cols-[1fr_auto_1fr]"
      >
        <ul className={`${BAR} m-0 hidden list-none justify-self-start px-0.5 min-[1200px]:flex`}>
          {NAV_LINKS.map((link) => (
            <li key={link.href}>
              <a href={link.href} className={LINK}>
                {link.label}
              </a>
            </li>
          ))}
        </ul>
        <a
          href={`#${HERO_ID}`}
          aria-label={fill('{nome}, início')}
          className={`${BAR} min-h-12 justify-center justify-self-center px-4 transition-colors duration-200 ease-mira hover:bg-white/80 min-[1200px]:w-[200px]`}
        >
          <SiteLogo size={22} nameClassName="text-[17px] max-[359px]:sr-only" />
        </a>
        <div className={`${BAR} justify-self-end gap-0.5 pl-1.5`}>
          <a href={BRAND.links.signIn} data-handoff="entrar" className={`${LINK} px-3`}>
            Entrar
          </a>
          <a
            href={BRAND.links.signUp}
            data-handoff="criar-conta"
            className="inline-flex min-h-11 items-center rounded-full bg-[#0B1530] px-4 text-[14px] font-semibold leading-none text-white transition-colors duration-200 ease-mira hover:bg-[#1D4ED8] md:px-5"
          >
            <span className="md:hidden">Criar conta</span>
            <span className="hidden md:inline">Criar conta grátis</span>
          </a>
        </div>
      </nav>
    </header>
  )
}
