import { BRAND, fill } from '../brand'
import { FOOTER_CALL, brandMarkSize, footerColumns } from './footer/links'
import { PillLink } from './kit/parts'
import { CONTAINER, LABEL } from './kit/tw'

/**
 * Rodapé (docs/MIRA_SITE.md, seção 4.12): a chamada final, os links (44 px cada), a linha de baixo e a marca
 * pontilhada gigante com `BRAND.name` (só CSS: funciona com qualquer nome). A coluna "Legal" só aparece quando
 * `BRAND.legal` tiver os endereços da política de privacidade e dos termos (ainda não há página pública deles).
 */
export function Footer() {
  const columns = footerColumns()
  return (
    <footer className="relative border-t border-[#CFCEC6] bg-[#DEDDD6] [overflow-x:clip]">
      <div className={`${CONTAINER} pt-16 md:pt-20`}>
        <div className="flex flex-col gap-6 border-b border-dashed border-[#C9C8C0] pb-10 md:flex-row md:items-end md:justify-between md:pb-12">
          <p className="max-w-[18ch] font-serif text-[28px] leading-[1.15] text-[#0B1530] md:text-[36px]">{FOOTER_CALL}</p>
          <PillLink href={BRAND.links.signUp} variant="ink" size="lg" handoff="criar-conta" className="self-start md:self-auto">
            Criar conta grátis
          </PillLink>
        </div>
        <nav aria-label="Rodapé" className="grid grid-cols-2 gap-x-6 gap-y-8 py-10 md:grid-cols-3 md:py-12">
          {columns.map((column) => (
            <div key={column.id}>
              <p id={`rodape-${column.id}`} className={LABEL}>
                {column.title}
              </p>
              <ul aria-labelledby={`rodape-${column.id}`} className="mt-2">
                {column.links.map((link) => (
                  <li key={link.href}>
                    <a
                      href={link.href}
                      data-handoff={link.handoff}
                      className={`inline-flex min-h-11 min-w-11 items-center rounded-sm text-[14px] text-[#26282E] underline-offset-4 hover:text-[#0B1530] hover:underline`}
                    >
                      {link.label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
        <div className="flex flex-col gap-1 border-t border-dashed border-[#C9C8C0] py-6 font-mono text-[12px] leading-[1.5] text-[#5E5D56] md:flex-row md:justify-between">
          <p>{fill(`© ${BRAND.year} {nome}. Feito no Brasil.`)}</p>
          <p>{fill('{A nome} é uma IA e pode errar.')}</p>
        </div>
      </div>
      {/* A marca pontilhada gigante, cortada embaixo (o nome sai de BRAND: troca sozinha). */}
      <div aria-hidden="true" className={`${CONTAINER} select-none`}>
        <div
          className="h-[0.6em] overflow-hidden whitespace-nowrap font-extrabold leading-[0.82] tracking-[-0.045em]"
          style={{ fontSize: brandMarkSize(BRAND.name) }}
        >
          <span className="block bg-[radial-gradient(#0B1530_1.3px,transparent_1.6px)] bg-[length:7px_7px] bg-clip-text text-transparent">
            {BRAND.name}
          </span>
        </div>
      </div>
    </footer>
  )
}
