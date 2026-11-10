import { Fragment } from 'react'
import type { CSSProperties } from 'react'
import { RobotFace } from '../../components/robot/RobotFace'
import { NECK, ROBOT_SIZE } from '../../components/robot/geometry'
import { fill } from '../brand'
import { F3_NEXO } from '../particles/formations'
import type { FormationId } from '../particles/formations'
import { THUMB, posterPaths, thumbPaths } from '../particles/poster'
import type { DotPath } from '../particles/poster'
import { Fio } from '../ui/Fio'
import { SEED, STAGE_SIZES } from './config'
import { CONTROL_LABELS, FACE_BUTTON_LABEL, STAGE_LABEL, STEP_CAPTIONS, STEP_IDS } from './phrases'

/**
 * O palco do herói, como sai do servidor (docs/MIRA_SITE.md, seções 4.2, 5 e 6). Frente HERO. O realce
 * `hero/heroClient.ts` liga o motor de partículas, a troca para o robô em SVG, o balão e os controles.
 *
 * - `[role=img]` com o nome `STAGE_LABEL`: o cartaz SVG da F1 (`particles/poster.ts`), o `<canvas>`, o `RobotFace`
 *   (variante pontos) e os nomes do nexo, no quadrado de `fitToStage()` (86% do menor lado, centrado: as unidades de
 *   contêiner `cqmin` fazem a mesma conta do motor, então canvas, cartaz e robô coincidem ponto a ponto);
 * - fora do `role=img` (dentro dele nada chega ao leitor de tela): o botão do rosto, o balão (vira `aria-live` só
 *   depois do primeiro toque), a legenda dos passos (`aria-hidden`) e os controles (44 × 44, só com o realce ligado);
 * - a versão parada (seção 5.6) já vem no HTML e o CSS escolhe (`motion-reduce:`): o rosto e o ministoryboard.
 *
 * Estados (atributos no palco, lidos pelo CSS): `data-phase` = `poster` (o cartaz, sem JavaScript) · `live` (o canvas
 * por cima) · `face` (o robô em SVG); `data-engine` = `webgl` · `canvas2d` · `static`; `data-labels` = `on`.
 */

/** O quadrado do robô dentro do palco (`fitToStage`: 86% do menor lado, centrado). */
const FRAME =
  'absolute left-1/2 top-1/2 aspect-square h-[86%] -translate-x-1/2 -translate-y-1/2 supports-[container-type:size]:h-[86cqmin] supports-[container-type:size]:w-[86cqmin]'

/** A altura do palco em cada largura (STAGE_SIZES; escrita por extenso para o Tailwind achar; um teste confere). */
export const STAGE_HEIGHT = 'h-[300px] md:h-[380px] lg:h-[440px] xl:h-[520px]'

/** Onde cada nome do nexo fica em volta do nó (unidades do quadro) e para que lado a pílula cresce. */
type Place = 'above' | 'below'
const LABEL_PLACE: Readonly<Record<string, Place>> = {
  'Sua empresa': 'below',
  Conversa: 'above',
  Áudio: 'above',
  'Seu site': 'above',
  'Notas fiscais': 'below',
  Lembretes: 'below',
  'WhatsApp · em breve': 'below',
}

export interface NexoLabel {
  readonly text: string
  readonly x: number
  readonly y: number
  readonly place: Place
  readonly soon: boolean
}

/** Os nomes do nexo (a partir de 768 px), na ordem em que aparecem: o centro primeiro. */
export const NEXO_LABELS: readonly NexoLabel[] = [
  { ...F3_NEXO.hub, soon: false },
  ...F3_NEXO.satellites.filter((s) => s.label).map((s) => ({ ...s, label: s.label as string, soon: Boolean(s.soon) })),
].map((n) => {
  const place = LABEL_PLACE[n.label] ?? 'below'
  const gap = n.r + 2.2
  return { text: n.label, x: n.x, y: place === 'above' ? n.y - gap : n.y + gap, place, soon: n.soon }
})

const pct = (units: number) => `${((units / ROBOT_SIZE) * 100).toFixed(3)}%`

function Dots({ paths }: { paths: readonly DotPath[] }) {
  return (
    <>
      {paths.map((p, k) => (
        <path
          key={k}
          d={p.d}
          fill="none"
          stroke={p.color}
          strokeOpacity={p.opacity}
          strokeWidth={p.width}
          strokeLinecap="round"
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </>
  )
}

const THUMBS: readonly FormationId[] = ['f1', 'f2', 'f3', 'f4']

function PauseIcon() {
  return (
    <svg aria-hidden="true" focusable="false" viewBox="0 0 16 16" className="h-4 w-4">
      <g className="group-aria-pressed/ctl:hidden" fill="currentColor">
        <rect x="3.5" y="2.5" width="3" height="11" rx="1" />
        <rect x="9.5" y="2.5" width="3" height="11" rx="1" />
      </g>
      <path className="hidden group-aria-pressed/ctl:block" fill="currentColor" d="M4.5 2.9v10.2a.8.8 0 0 0 1.2.7l8-5.1a.8.8 0 0 0 0-1.4l-8-5.1a.8.8 0 0 0-1.2.7Z" />
    </svg>
  )
}

function ReplayIcon() {
  return (
    <svg aria-hidden="true" focusable="false" viewBox="0 0 16 16" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3.2 6.2A5.2 5.2 0 1 1 3 9.6" />
      <path d="M2.6 2.8v3.6h3.6" />
    </svg>
  )
}

const CONTROL =
  'group/ctl relative inline-flex h-11 w-11 [&[hidden]]:hidden items-center justify-center rounded-full bg-[#F2F1EC] text-[#0B1530] shadow-[inset_0_1px_0_rgba(255,255,255,.7),0_1px_2px_rgba(11,21,48,.06),0_8px_24px_-12px_rgba(11,21,48,.18)] ring-1 ring-black/[.06] transition-colors duration-200 hover:bg-white aria-pressed:bg-[#0B1530] aria-pressed:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#1D4ED8]'

const TIP =
  'pointer-events-none absolute bottom-full right-0 mb-2 whitespace-nowrap rounded-md bg-[#0B1530] px-2 py-1 text-[12px] font-medium leading-tight text-white opacity-0 transition-opacity duration-150 group-hover/ctl:opacity-100 group-focus-visible/ctl:opacity-100'

export function HeroStage() {
  const poster = posterPaths({ seed: SEED })
  const captions = STEP_CAPTIONS.map((c) => fill(c))
  const neck: CSSProperties = {
    // O pescoço do robô (de onde sai o fio do nexo), para o ramo do herói (ui/Fio.tsx) se prender.
    ['--hero-neck-y' as string]: `calc(50% + 86cqmin * ${(NECK.y / ROBOT_SIZE - 0.5).toFixed(4)})`,
  }

  return (
    <div
      className="group/hero relative mx-auto w-full max-w-[704px] lg:mr-0 lg:max-w-[560px]"
      data-enhance="hero"
      data-engine="static"
      data-phase="poster"
      data-step={STEP_IDS[0]}
    >
      <div data-hero="draw" className={`relative border-b border-dashed border-[#C9C8C0] [container-type:size] ${STAGE_HEIGHT}`} style={neck}>
        <div data-hero="art" role="img" aria-label={fill(STAGE_LABEL)} className="absolute inset-0 touch-pan-y overflow-hidden">
          <svg
            data-hero="poster"
            viewBox="0 0 120 120"
            overflow="visible"
            aria-hidden="true"
            focusable="false"
            className={`${FRAME} pointer-events-none overflow-visible transition-opacity duration-0 group-data-[phase=face]/hero:opacity-0 group-data-[phase=live]/hero:opacity-0 group-data-[phase=live]/hero:delay-300 motion-reduce:hidden`}
          >
            <Dots paths={poster} />
          </svg>
          <canvas
            data-hero="canvas"
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 h-full w-full opacity-0 transition-opacity duration-300 ease-out group-data-[phase=live]/hero:opacity-100 group-data-[phase=face]/hero:duration-[350ms] motion-reduce:hidden"
          />
          <div
            data-hero="face"
            className={`${FRAME} pointer-events-none opacity-0 transition-opacity duration-[350ms] ease-out group-data-[phase=face]/hero:opacity-100 motion-reduce:opacity-100`}
          >
            <RobotFace size={STAGE_SIZES.desktop.height} variant="dots" state="idle" className="block h-full w-full" />
          </div>
          <ul data-hero="labels" aria-hidden="true" className={`${FRAME} pointer-events-none m-0 hidden list-none p-0 md:block motion-reduce:!hidden`}>
            {NEXO_LABELS.map((label, i) => (
              <li
                key={label.text}
                className={`absolute whitespace-nowrap rounded-full px-2.5 py-[5px] text-[12px] leading-none opacity-0 transition-[opacity,transform] duration-300 ease-out group-data-[labels=on]/hero:opacity-100 group-data-[labels=on]/hero:[transition-delay:calc(var(--i)*80ms)] ${
                  label.place === 'above'
                    ? '-translate-x-1/2 -translate-y-full group-data-[labels=on]/hero:-translate-y-[calc(100%+2px)]'
                    : '-translate-x-1/2 group-data-[labels=on]/hero:translate-y-[2px]'
                } ${
                  label.soon
                    ? 'border border-dashed border-[#7A7970] bg-[#F2F1EC]/90 font-medium text-[#5E5D56]'
                    : 'bg-[#F2F1EC] font-semibold text-[#0B1530] shadow-[0_1px_2px_rgba(11,21,48,.08),0_6px_16px_-10px_rgba(11,21,48,.3)] ring-1 ring-black/[.06]'
                }`}
                style={{ left: pct(label.x), top: pct(label.y), ['--i' as string]: i }}
              >
                {label.text}
              </li>
            ))}
          </ul>
        </div>

        {/* O rosto é um botão (depois que ele se forma): cada toque, uma frase. */}
        <button
          type="button"
          data-hero="facebtn"
          aria-label={fill(FACE_BUTTON_LABEL)}
          hidden
          className={`${FRAME} cursor-pointer rounded-[32px] bg-transparent p-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#1D4ED8]`}
        />

        <span data-hero="neck" aria-hidden="true" className="pointer-events-none absolute left-1/2 top-[var(--hero-neck-y)] h-px w-px" />
        <Fio section="inicio" kind="branch-hero" />
      </div>

      {/*
        O balão do robô: no celular, logo embaixo do rosto (o espaço fica reservado: nada pula quando ele aparece); a
        partir de 768 px, em cima, à esquerda do rosto.
      */}
      <div className="pointer-events-none flex min-h-[76px] items-start justify-center pt-2.5 md:absolute md:left-0 md:top-[4%] md:z-10 md:block md:min-h-0 md:p-0">
        <p
          data-hero="bubble"
          className="pointer-events-auto invisible m-0 w-max max-w-[min(280px,100%)] rounded-[18px] rounded-tl-[6px] bg-white px-3.5 py-2.5 text-left text-[15px] leading-snug text-[#0B1530] shadow-[0_1px_2px_rgba(11,21,48,.06),0_10px_28px_-12px_rgba(11,21,48,.28)] ring-1 ring-black/[.05] md:max-w-[240px] md:rounded-[18px] md:rounded-br-[6px]"
        >
          <span data-bubble="live" className="sr-only" />
          <span data-bubble="typed" aria-hidden="true" />
        </p>
      </div>

      {/* Embaixo: a legenda dos passos à esquerda e os controles à direita. */}
      <div className="flex min-h-11 items-center justify-between gap-3 md:mt-3 motion-reduce:hidden">
        <p data-hero="caption" aria-hidden="true" className="m-0 font-mono text-[12px] leading-tight text-[#5E5D56]">
          <span className="hidden md:inline">
            {captions.map((caption, i) => (
              <Fragment key={STEP_IDS[i]}>
                {i > 0 ? <span className="px-1.5">→</span> : null}
                <span data-step={STEP_IDS[i]} data-active={i === 0 ? 'true' : undefined} className="transition-colors duration-300 data-[active=true]:text-[#0B1530]">
                  {caption}
                </span>
              </Fragment>
            ))}
          </span>
          <span data-hero="caption-compact" className="md:hidden">
            {`1/${captions.length} · ${captions[0]}`}
          </span>
        </p>
        <div data-hero="controls" hidden className="flex shrink-0 items-center gap-2 [&[hidden]]:hidden">
          <button type="button" data-control="replay" hidden aria-label={CONTROL_LABELS.replay} className={CONTROL}>
            <ReplayIcon />
            <span aria-hidden="true" className={TIP}>
              {CONTROL_LABELS.replay}
            </span>
          </button>
          <button type="button" data-control="pause" aria-pressed="false" aria-label={CONTROL_LABELS.pause} className={CONTROL}>
            <PauseIcon />
            <span aria-hidden="true" className={TIP}>
              {CONTROL_LABELS.pause}
            </span>
          </button>
        </div>
      </div>

      {/* A versão parada (menos movimento): pontos → loja → nexo → rosto, com as mesmas legendas. */}
      <div aria-hidden="true" className="mt-4 hidden items-start justify-center gap-1 motion-reduce:flex">
        {THUMBS.map((id, i) => (
          <Fragment key={id}>
            {i > 0 ? <span className="mt-[14px] px-0.5 font-mono text-[12px] text-[#5E5D56]">→</span> : null}
            <span className="flex w-16 flex-col items-center gap-1 text-center">
              <svg width={THUMB.width} height={THUMB.height} viewBox={THUMB.viewBox} focusable="false" className="block">
                <Dots paths={thumbPaths(id, SEED)} />
              </svg>
              <span className="font-mono text-[12px] leading-tight text-[#5E5D56]">{captions[i]}</span>
            </span>
          </Fragment>
        ))}
      </div>
    </div>
  )
}
