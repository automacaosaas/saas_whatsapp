import type { CSSProperties } from 'react'
import { COLORS } from '../brand'
import { AGENDA } from '../data/cenario'
import { Icon } from '../ui/Icon'
import { SYMBOL } from '../ui/brandSvg'
import { AgendaPage, ApprovalCard, Bubble, NotaFiscal, PixCard } from '../ui/objects'
import { cardVars, lightVars, posterVars, starVars } from './cardVars'
import { HERO_CARDS, LATTICE, ORBIT_DOTS, SYSTEM_SIZE_IDS, referenceSystem } from './system'
import type { HeroCardId, System, SystemSize } from './system'

/** O nome da imagem inteira (os cartões e o desenho são decoração: o palco é uma imagem só). */
export const STAGE_LABEL =
  'A Luvela, um planeta em forma de lua que segura uma luz acesa. Em volta dela, em órbita, o dia a dia da empresa: uma mensagem de cliente, a agenda, uma cobrança no Pix, uma nota fiscal e um cartão em que a Luvela pede o seu ok.'

/** O nome do botão que toca a história de novo (só o ícone aparece). */
export const REPLAY_LABEL = 'Ver a animação de novo'

const f = (value: number) => String(Math.round(value * 100) / 100)

/** Meia órbita: a de trás passa por cima do centro; a da frente, por baixo. */
function halfOrbit(s: System, orbit: 'inner' | 'outer', front: boolean): string {
  const { rx, ry } = s[orbit]
  return front
    ? `M${f(s.cx + rx)} ${f(s.cy)}A${f(rx)} ${f(ry)} 0 0 1 ${f(s.cx - rx)} ${f(s.cy)}`
    : `M${f(s.cx - rx)} ${f(s.cy)}A${f(rx)} ${f(ry)} 0 0 1 ${f(s.cx + rx)} ${f(s.cy)}`
}

/** Os pontos das órbitas: um traço de comprimento zero com ponta redonda vira um ponto (um elemento só por metade). */
const DOTS = { fill: 'none', strokeLinecap: 'round', strokeWidth: ORBIT_DOTS.width, strokeDasharray: `0 ${ORBIT_DOTS.dash}`, vectorEffect: 'non-scaling-stroke' } as const

/** O que fica atrás dos cartões de trás: o halo e as metades de trás das órbitas. */
function BackLayer({ size }: { size: SystemSize }) {
  const s = referenceSystem(size)
  const id = `hs-${size}`
  return (
    <svg className={`hero__svg hero__svg--back hero__svg--${size}`} viewBox={`0 0 ${s.w} ${s.h}`} aria-hidden="true" focusable="false">
      <defs>
        <radialGradient id={`${id}-halo`} cx={f(s.cx)} cy={f(s.cy)} r={f(s.R * 2.3)} gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor={COLORS.luar} stopOpacity=".12" />
          <stop offset=".45" stopColor={COLORS.luar} stopOpacity=".035" />
          <stop offset="1" stopColor={COLORS.luar} stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx={f(s.cx)} cy={f(s.cy)} r={f(s.R * 2.3)} fill={`url(#${id}-halo)`} />
      <path d={halfOrbit(s, 'outer', false)} stroke={COLORS.luar} strokeOpacity={ORBIT_DOTS.outer} {...DOTS} />
      <path d={halfOrbit(s, 'inner', false)} stroke={COLORS.luar} strokeOpacity={ORBIT_DOTS.inner} {...DOTS} />
    </svg>
  )
}

/** O planeta e as metades da frente das órbitas (por cima dos cartões de trás, por baixo dos da frente). */
function FrontLayer({ size }: { size: SystemSize }) {
  const s = referenceSystem(size)
  const id = `hs-${size}`
  const { cx, cy, R, k, light, night } = s
  const crescent = SYMBOL.paths[0]
  // O símbolo tem a lua de raio 50 centrada em (50; 36,72): escala R/50 e leva o centro para (cx, cy).
  const place = `translate(${f(cx - R)} ${f(cy - 36.72 * k)}) scale(${f(k)})`
  const phone = size === 'phone'
  return (
    <svg className={`hero__svg hero__svg--front hero__svg--${size}`} viewBox={`0 0 ${s.w} ${s.h}`} aria-hidden="true" focusable="false">
      <defs>
        <radialGradient id={`${id}-night`} cx={f(light.x)} cy={f(light.y)} r={f(R * 1.3)} gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor={COLORS.anil} />
          <stop offset=".5" stopColor={COLORS.anilNoite} />
          <stop offset="1" stopColor={COLORS.escuroSuperficie} />
        </radialGradient>
        <radialGradient id={`${id}-warm`} cx={f(light.x)} cy={f(light.y)} r={f(R * 0.95)} gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor={COLORS.chama} stopOpacity=".5" />
          <stop offset=".3" stopColor={COLORS.chama} stopOpacity=".16" />
          <stop offset="1" stopColor={COLORS.chama} stopOpacity="0" />
        </radialGradient>
        <radialGradient id={`${id}-shade`} cx={f(cx + R * 0.3)} cy={f(cy + R * 0.78)} r={f(R * 1.25)} gradientUnits="userSpaceOnUse">
          <stop offset=".72" stopColor={COLORS.noite} stopOpacity="0" />
          <stop offset="1" stopColor={COLORS.noite} stopOpacity=".09" />
        </radialGradient>
        <clipPath id={`${id}-disc`}>
          <circle cx={f(cx)} cy={f(cy)} r={f(R)} />
        </clipPath>
        <clipPath id={`${id}-nightside`}>
          <circle cx={f(night.x)} cy={f(night.y)} r={f(night.r)} />
        </clipPath>
        <clipPath id={`${id}-out`}>
          <path
            clipRule="evenodd"
            d={`M-10 -10H${s.w + 10}V${s.h + 10}H-10ZM${f(cx - R)} ${f(cy)}a${f(R)} ${f(R)} 0 1 0 ${f(2 * R)} 0a${f(R)} ${f(R)} 0 1 0 ${f(-2 * R)} 0Z`}
          />
        </clipPath>
      </defs>
      <g data-planet="">
        <circle cx={f(cx)} cy={f(cy)} r={f(R)} fill={`url(#${id}-night)`} />
        <g clipPath={`url(#${id}-disc)`}>
          <g clipPath={`url(#${id}-nightside)`}>
            <g
              transform={`rotate(${LATTICE.tiltDeg} ${f(cx)} ${f(cy)})`}
              fill="none"
              stroke={COLORS.luar}
              strokeOpacity={LATTICE.opacity}
              strokeWidth={phone ? LATTICE.widthPhone : LATTICE.width}
              strokeDasharray={`0 ${phone ? LATTICE.dashPhone : LATTICE.dash}`}
              strokeLinecap="round"
            >
              {LATTICE.latitudes.map((deg) => {
                const p = (deg * Math.PI) / 180
                return <ellipse key={deg} cx={f(cx)} cy={f(cy + R * Math.sin(p))} rx={f(R * Math.cos(p))} ry={f(R * Math.cos(p) * LATTICE.squash)} />
              })}
              <ellipse cx={f(cx)} cy={f(cy)} rx={f(R * LATTICE.meridian)} ry={f(R)} />
            </g>
          </g>
          <circle data-glow="" cx={f(light.x)} cy={f(light.y)} r={f(R * 0.95)} fill={`url(#${id}-warm)`} />
        </g>
        <path d={crescent} transform={place} fill={COLORS.luar} />
        <path d={crescent} transform={place} fill={`url(#${id}-shade)`} />
        <circle cx={f(cx)} cy={f(cy)} r={f(R)} fill="none" stroke={COLORS.escuroApagado} strokeOpacity=".32" strokeWidth="1" />
        <circle cx={f(light.x)} cy={f(light.y)} r={f(light.r)} fill={COLORS.chama} />
      </g>
      <g clipPath={`url(#${id}-out)`}>
        <path d={halfOrbit(s, 'outer', true)} stroke={COLORS.luar} strokeOpacity={ORBIT_DOTS.outer} {...DOTS} />
        <path d={halfOrbit(s, 'inner', true)} stroke={COLORS.luar} strokeOpacity={ORBIT_DOTS.inner} {...DOTS} />
      </g>
      {/* A órbita de dentro também passa por cima do crescente, em pontos noite. */}
      <path d={halfOrbit(s, 'inner', true)} stroke={COLORS.noite} strokeOpacity=".5" clipPath={`url(#${id}-disc)`} {...DOTS} />
    </svg>
  )
}

/** O conteúdo de cada cartão, feito com os objetos de ui/objects. Os de trás não têm texto nenhum. */
function CardContent({ id }: { id: HeroCardId }) {
  switch (id) {
    case 'aprovacao':
      return <ApprovalCard question="Marcar este lembrete?" detail="Ligar para o fornecedor · sex., 9h" accept="Marcar" mark />
    case 'mensagem':
      return (
        <span className="hero__msg" aria-hidden="true">
          <Bubble from="outro">Tem horário amanhã à tarde?</Bubble>
          <span className="t-mono hero__msg-meta">cliente · 10:02</span>
        </span>
      )
    case 'agenda':
      return <AgendaPage weekday={AGENDA.diaDaSemana} day={AGENDA.dia} rows={[AGENDA.linhas[1]]} size="mini" />
    case 'pix':
      return <PixCard payee="" amount="" size="mini" />
    case 'nota':
      return <NotaFiscal face="papel" size="mini" />
  }
}

/**
 * O cartaz do céu de dados (spec 1.4): o que o palco mostra, com JavaScript e movimento, até o motor chegar. Um
 * `<text>` por leva e passo de opacidade, com as posições em % do palco (os dígitos ficam em 12 px em qualquer
 * largura), e a estrela quente, que na história desce para o colo da lua. Como na poeira de dados, os dígitos são a
 * máscara de um bloco luar (hero/digits.ts; as imagens vêm em variáveis CSS, `posterVars`): o cartaz não disputa o
 * LCP com o H1 e não põe texto na página. Sem
 * JavaScript ou com menos movimento, o céu não aparece. O realce põe o `<canvas>` do motor aqui dentro.
 */
function Sky() {
  return (
    <div className="hero__sky" aria-hidden="true" data-hero-sky="" style={posterVars()}>
      <span className="hero__poster" />
      <span className="hero__star" style={starVars()} />
    </div>
  )
}

/**
 * O palco do herói no estado final (spec v2, 1.2 e 1.5): o planeta, as duas órbitas pontilhadas e os cartões em
 * órbita. É o que o servidor desenha, o que fica sem JavaScript e com menos movimento, e o fim da história.
 *
 * Camadas, de trás para a frente: o céu (o cartaz e, na história, o canvas) → halo e metades de trás das órbitas →
 * cartões de trás → planeta e metades da frente → cartões da frente. Um SVG por largura de referência (o CSS mostra um
 * só); os cartões são HTML, em % do palco.
 *
 * Ganchos (spec 5.1): o palco é `data-enhance="hero scrub"`, `data-scrub="hero"` com `--p:0`, `data-engine="static"`
 * (o realce troca para `webgl` ou `canvas2d` e escreve `data-phase`, `data-started-at` e `data-done-at`). A luz tem a
 * âncora `data-light="heroi"`. O botão de ver de novo fica no palco, FORA da imagem (o que está dentro de `role="img"`
 * não chega ao leitor de tela), e nasce escondido: só o realce o mostra, depois do fim.
 */
export function HeroStage() {
  return (
    <div className="hero__stage" data-enhance="hero scrub" data-scrub="hero" data-engine="static" style={{ '--p': 0 } as CSSProperties}>
      <Sky />
      <div className="hero__system" role="img" aria-label={STAGE_LABEL} data-hero-system="">
        {SYSTEM_SIZE_IDS.map((size) => (
          <BackLayer key={size} size={size} />
        ))}
        {SYSTEM_SIZE_IDS.map((size) => (
          <FrontLayer key={size} size={size} />
        ))}
        {HERO_CARDS.map((card) => {
          const { style, off } = cardVars(card)
          return (
            <span
              key={card.id}
              className={`hero__card hero__card--${card.depth}${card.depth === 'back' ? ' lv-back' : ''}`}
              data-hero-card={card.id}
              data-depth={card.depth}
              data-off={off || undefined}
              style={style}
              aria-hidden="true"
            >
              <span className="hero__card-in">
                <CardContent id={card.id} />
              </span>
            </span>
          )
        })}
        <span className="hero__light" data-light="heroi" style={lightVars()} aria-hidden="true" />
      </div>
      <button type="button" className="hero__replay" aria-label={REPLAY_LABEL} data-hero-replay="" data-js-only="" hidden>
        <span className="hero__replay-icon" aria-hidden="true">
          <Icon name="rotate-ccw" size={14} />
        </span>
      </button>
    </div>
  )
}
