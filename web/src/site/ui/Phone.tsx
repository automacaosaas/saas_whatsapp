import type { ReactNode } from 'react'
import { cx } from './tokens'
import type { PhoneSize } from './tokens'

export interface PhoneProps {
  /** `lg` = 300 × 620, `sm` = 262 × 540 (px de CSS). O aparelho nunca é escalado: o texto da tela fica em 12 px ou mais. */
  size: PhoneSize
  /** O metal da moldura: `titanio` (o celular do dono) ou `grafite` (o de quem fala com a empresa). */
  finish: 'titanio' | 'grafite'
  /** A hora na barra de cima ("10:02"). */
  time: string
  /** O nome acessível do grupo ("Celular da Marina: conversa com o Studio Bela"). */
  label: string
  /** O fundo da tela: `app` (fundo-app, o app da Luvela) ou `conversa` (papel com uma grade de pontos). */
  screen: 'app' | 'conversa'
  className?: string
  /** A tela: tudo o que vai dentro é de quem usa (cabeçalho, conversa, barra de escrever). */
  children?: ReactNode
}

/** Sinal, wi-fi e bateria: formas pequenas, sem marca de ninguém. */
function StatusSigns() {
  return (
    <svg className="lv-phone__signs" width="60" height="12" viewBox="0 0 60 12" fill="currentColor" aria-hidden="true" focusable="false">
      <rect x="0" y="7" width="3" height="4" rx="1" />
      <rect x="4.5" y="5" width="3" height="6" rx="1" />
      <rect x="9" y="3" width="3" height="8" rx="1" />
      <rect x="13.5" y="1" width="3" height="10" rx="1" />
      <path d="M21.4 4.4a8.6 8.6 0 0 1 11.2 0M23.6 6.9a5.2 5.2 0 0 1 6.8 0" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="27" cy="9.6" r="1.3" />
      <rect x="39.6" y="1.6" width="17.8" height="8.8" rx="2.6" fill="none" stroke="currentColor" strokeOpacity=".45" strokeWidth="1.2" />
      <rect x="41.4" y="3.4" width="12.4" height="5.2" rx="1.3" />
      <rect x="58.4" y="4.3" width="1.4" height="3.4" rx=".7" opacity=".45" />
    </svg>
  )
}

/**
 * O celular (spec v2, 4.6): moldura de metal de 4 px, vidro preto de 10 px, tela com raio de 0,13 × a largura, ilha
 * de 84 × 24 com a lente, quatro botões na lateral, reflexo no vidro, duas camadas de espessura e a sombra no chão.
 * Só 2D (giros no plano, sem `preserve-3d`). A tela é os `children`.
 *
 * O reflexo do vidro desliza com `--gx` (de −1 a 1): ponha `data-enhance="tilt" data-tilt="glare"` no palco dos
 * celulares, ou use `createTilt(el, { mode: 'glare' })` de ui/bits/TiltedCard/tilt.ts dentro de uma ilha.
 */
export function Phone({ size, finish, time, label, screen, className, children }: PhoneProps) {
  return (
    <div role="group" aria-label={label} className={cx('lv-phone', `lv-phone--${size}`, `lv-phone--${finish}`, className)} data-phone-size={size}>
      <span className="lv-phone__ground" aria-hidden="true" />
      <span className="lv-phone__edge" aria-hidden="true" />
      <span className="lv-phone__edge" aria-hidden="true" />
      <span className="lv-phone__key lv-phone__key--1" aria-hidden="true" />
      <span className="lv-phone__key lv-phone__key--2" aria-hidden="true" />
      <span className="lv-phone__key lv-phone__key--3" aria-hidden="true" />
      <span className="lv-phone__key lv-phone__key--4" aria-hidden="true" />
      <div className="lv-phone__frame">
        <div className="lv-phone__bezel">
          <div className={`lv-phone__screen lv-phone__screen--${screen}`} data-phone-screen={screen}>
            <div className="lv-phone__status" aria-hidden="true">
              <span>{time}</span>
              <StatusSigns />
            </div>
            <span className="lv-phone__island" aria-hidden="true" />
            <div className="lv-phone__body">{children}</div>
            <span className="lv-phone__glare" aria-hidden="true" />
          </div>
        </div>
      </div>
    </div>
  )
}
