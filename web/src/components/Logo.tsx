import { useId } from 'react'
import { APP_NAME } from '../config'

interface Props {
  size?: number
  withName?: boolean
}

/** Marca da Mira: íris branca com a pupila deslocada e um brilho, sobre o degradê azul → verde. */
export function Logo({ size = 28, withName = true }: Props) {
  // Id próprio por instância: um degradê dentro de algo escondido (display: none) não pinta as outras cópias.
  const gradient = `${useId()}mira`
  return (
    <span className="inline-flex items-center gap-2">
      <svg
        width={size}
        height={size}
        viewBox="0 0 64 64"
        className="shrink-0"
        role={withName ? undefined : 'img'}
        aria-label={withName ? undefined : APP_NAME}
        aria-hidden={withName ? true : undefined}
      >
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
      {withName && <span className="text-[17px] font-bold tracking-tight text-mira-ink">{APP_NAME}</span>}
    </span>
  )
}
