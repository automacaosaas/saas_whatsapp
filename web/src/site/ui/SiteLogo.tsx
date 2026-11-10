import { useId } from 'react'
import { BRAND } from '../brand'

export interface SiteLogoProps {
  /** Lado do símbolo em px (22 na navegação). */
  size?: number
  /** Só o símbolo, com o nome para leitor de tela (navegação abaixo de 360 px). */
  nameHidden?: boolean
  /** Classes do nome (o tamanho do texto acompanha o lugar). */
  nameClassName?: string
}

/**
 * O logo no site (docs/MIRA_SITE.md, seção 2.1): o símbolo do app (quadrado com o degradê azul → verde e a íris
 * branca, o mesmo desenho de public/logo.svg) + `BRAND.name` em Plus Jakarta Sans 700, tracking-tight. O `Logo` do
 * app lê o nome de config.ts; este lê de brand.ts. O símbolo é decoração (o nome está ao lado, em texto ou `sr-only`).
 */
export function SiteLogo({ size = 22, nameHidden = false, nameClassName = 'text-[17px]' }: SiteLogoProps) {
  // Id próprio por desenho (um degradê dentro de algo escondido não pinta as outras cópias); só letras e números.
  const gradient = `logo${useId().replace(/[^a-zA-Z0-9]/g, '')}`
  return (
    <span className="inline-flex items-center gap-2">
      <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true" focusable="false" className="shrink-0">
        <defs>
          <linearGradient id={gradient} x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
            <stop offset="0" stopColor="#2563EB" />
            <stop offset=".5" stopColor="#14B8A6" />
            <stop offset="1" stopColor="#10B981" />
          </linearGradient>
        </defs>
        <rect width="64" height="64" rx="14" fill={`url(#${gradient})`} />
        <circle cx="32" cy="32" r="13.75" fill="none" stroke="#fff" strokeWidth="4.5" />
        <circle cx="35.2" cy="29.2" r="5.4" fill="#fff" />
        <circle cx="33.4" cy="27.4" r="1.6" fill={`url(#${gradient})`} />
      </svg>
      <span className={nameHidden ? 'sr-only' : `${nameClassName} font-bold leading-none tracking-tight text-[#0B1530]`}>
        {BRAND.name}
      </span>
    </span>
  )
}
