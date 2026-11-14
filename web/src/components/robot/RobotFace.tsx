import { memo } from 'react'
import type { CSSProperties, Ref } from 'react'
import {
  ANTENNA,
  EARS,
  EYE_CENTERS,
  HEAD,
  HEAD_DOT_OPACITY,
  HEAD_DOT_R,
  HEAD_PATH,
  ROBOT_COLORS,
  ROBOT_VIEWBOX,
  SOLID,
  circlesPath,
  headDots,
  offsetPath,
} from './geometry'
import {
  RING_DASH,
  SOLID_RING_SCALE,
  THOUGHT_DOTS,
  eyeSpec,
  eyeTransform,
  featureColor,
  fmt,
  mouthPaint,
  mouthPath,
  pupilColor,
  pupilTransform,
  robotLook,
  scaleAround,
  tipCircle,
  variantFor,
} from './look'
import type { RobotLook, RobotState, RobotVariant } from './look'

export type { RobotState, RobotVariant } from './look'

export interface RobotFaceProps {
  /** Lado em px. Abaixo de 64 px (`DOTS_MIN_PX`), a variante cheia. */
  size: number
  /** Força a variante; sem ela, vale o tamanho. */
  variant?: RobotVariant
  /**
   * O estado desenhado (o do HTML do servidor). Com um `robotController` ligado ao SVG, a troca de estado é dele
   * (`setState`): não mude o estado por aqui ao mesmo tempo.
   */
  state?: RobotState
  /**
   * A luz da antena acesa (o padrão). Uma luz por tela: só o robô vivo da tela acende a dele; os avatares e as
   * réplicas vão apagados (`false`), com a ponta da cor do corpo em todos os estados. Fica no SVG como
   * `data-lit="false"`, que o `robotController` lê.
   */
  lit?: boolean
  className?: string
  style?: CSSProperties
  ref?: Ref<SVGSVGElement>
}

// Os pontos não mudam: um caminho só para cada grupo, calculado uma vez.
const HEAD_DOTS_D = circlesPath(headDots, HEAD_DOT_R)
const EARS_D = circlesPath(EARS.dots, EARS.r)
const STEM_D = circlesPath(ANTENNA.stem, ANTENNA.stemR)
const SOLID_STEM_D = `M${SOLID.stem.from.x} ${SOLID.stem.from.y}V${SOLID.stem.to.y}`
const SOLID_RING_TRANSFORM = scaleAround({ x: HEAD.cx, y: HEAD.cy }, SOLID_RING_SCALE) ?? undefined

/** As pálpebras de lua já no lugar de cada olho (os caminhos de brand/persona/rosto-*-piscadinha.svg). */
const LIDS: Record<RobotVariant, Record<'left' | 'right', string>> = {
  dots: {
    left: offsetPath(eyeSpec('dots').lid, EYE_CENTERS.left.x, EYE_CENTERS.left.y),
    right: offsetPath(eyeSpec('dots').lid, EYE_CENTERS.right.x, EYE_CENTERS.right.y),
  },
  solid: {
    left: offsetPath(eyeSpec('solid').lid, EYE_CENTERS.left.x, EYE_CENTERS.left.y),
    right: offsetPath(eyeSpec('solid').lid, EYE_CENTERS.right.x, EYE_CENTERS.right.y),
  },
}

/**
 * O robô da marca em SVG, o rosto da Luvela (docs/MIRA_SITE.md, seção 6; brand/persona), desenhado de `geometry.ts`
 * em cores chapadas: nítido em qualquer tamanho e igual no servidor e no navegador, sem nenhum id (dá para ter muitos
 * na mesma tela). É só o desenho, sempre `aria-hidden`: quem usa dá o nome (o botão, o `role="img"`, o texto ao lado).
 * Nada se move aqui; o piscar, o olhar, a fala e os laços de cada estado vêm do `robotController`, que acha as partes
 * pelos ganchos `data-part`.
 *
 * - **pontos** (64 px ou mais): o contorno de 48 pontos, os olhos de lua cheia noite com o brilho luar, a boca de lua
 *   deitada e a luz da antena. As posições são as mesmas que as partículas do herói usam (`ROBOT_PARTS`).
 * - **cheia** (menos de 64 px): a cabeça anil-noite, as orelhas noite e o rosto em luar.
 */
export const RobotFace = memo(function RobotFace({
  size,
  variant: forced,
  state = 'idle',
  lit = true,
  className,
  style,
  ref,
}: RobotFaceProps) {
  const variant = forced ?? variantFor(size)
  const look = robotLook(state, variant, lit)
  const tip = tipCircle(variant)
  const mouth = mouthPaint(look.mouth, variant)

  return (
    <svg
      ref={ref}
      data-robot=""
      data-variant={variant}
      data-state={state}
      data-lit={lit ? undefined : 'false'}
      viewBox={ROBOT_VIEWBOX}
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className={className}
      style={style}
    >
      {/* "Não deu": o rosto a 75%. */}
      <g data-part="face" opacity={look.dim ? 0.75 : undefined}>
        {variant === 'dots' ? (
          <>
            <path data-part="head" d={HEAD_DOTS_D} fill={ROBOT_COLORS.ink} fillOpacity={HEAD_DOT_OPACITY} />
            {/* Agindo: um arco azul de 2 px corre pelo contorno (28% dele). */}
            <path
              data-part="ring"
              d={HEAD_PATH}
              pathLength={100}
              fill="none"
              stroke={ROBOT_COLORS.blue}
              strokeWidth={2}
              strokeLinecap="round"
              strokeDasharray={RING_DASH}
              vectorEffect="non-scaling-stroke"
              display={look.ring ? undefined : 'none'}
            />
            <path data-part="ears" d={EARS_D} fill={ROBOT_COLORS.ink} fillOpacity={EARS.opacity} />
            <path data-part="stem" d={STEM_D} fill={ROBOT_COLORS.ink} fillOpacity={ANTENNA.stemOpacity} />
          </>
        ) : (
          <>
            <g data-part="ears" fill={ROBOT_COLORS.ink}>
              {SOLID.ears.map((ear) => (
                <rect key={ear.x} x={ear.x} y={ear.y} width={ear.width} height={ear.height} rx={ear.r} />
              ))}
            </g>
            <path
              data-part="stem"
              d={SOLID_STEM_D}
              stroke={ROBOT_COLORS.anilNoite}
              strokeWidth={SOLID.stem.width}
              strokeLinecap="round"
            />
          </>
        )}

        <Antenna tip={tip} look={look} />

        {variant === 'solid' && (
          <>
            <path data-part="head" d={HEAD_PATH} fill={ROBOT_COLORS.anilNoite} />
            {/* Agindo: o arco corre por dentro da cabeça, em luar. */}
            <path
              data-part="ring"
              d={HEAD_PATH}
              transform={SOLID_RING_TRANSFORM}
              pathLength={100}
              fill="none"
              stroke={ROBOT_COLORS.luar}
              strokeOpacity={0.9}
              strokeWidth={6}
              strokeLinecap="round"
              strokeDasharray={RING_DASH}
              display={look.ring ? undefined : 'none'}
            />
          </>
        )}

        <Eye side="left" variant={variant} look={look} />
        <Eye side="right" variant={variant} look={look} />

        <path
          data-part="mouth"
          d={mouthPath(look.mouth)}
          fill={mouth.fill}
          stroke={mouth.stroke}
          strokeWidth={mouth.width}
          strokeLinecap="round"
          strokeLinejoin="round"
        />

        {variant === 'dots' && (
          <g data-part="thought" fill={ROBOT_COLORS.ink} display={look.thought ? undefined : 'none'}>
            {THOUGHT_DOTS.map((dot) => (
              <circle key={dot.x} cx={dot.x} cy={dot.y} r={dot.r} opacity={dot.opacity} />
            ))}
          </g>
        )}
      </g>
    </svg>
  )
})

/** A luz de status e o anel do "tem algo para você" (escondido até o gesto). */
function Antenna({ tip, look }: { tip: { x: number; y: number; r: number }; look: RobotLook }) {
  return (
    <>
      <circle
        data-part="halo"
        cx={tip.x}
        cy={tip.y}
        r={tip.r}
        fill="none"
        stroke={ROBOT_COLORS.accent}
        strokeWidth={1.2}
        display="none"
      />
      <circle
        data-part="tip"
        cx={tip.x}
        cy={tip.y}
        r={tip.r}
        fill={look.tip.color}
        opacity={look.tip.opacity === 1 ? undefined : look.tip.opacity}
      />
    </>
  )
}

/**
 * Um olho: a lua cheia (o disco e a pupila, dentro de `open-*`, então a pálpebra troca o olho inteiro), a pálpebra de
 * lua do "feito" e da piscadinha (`arc-*`) e o traço reto do "não deu" (`line-*`).
 */
function Eye({ side, variant, look }: { side: 'left' | 'right'; variant: RobotVariant; look: RobotLook }) {
  const c = EYE_CENTERS[side]
  const e = eyeSpec(variant)
  const color = featureColor(variant)
  return (
    <g data-part={`eye-${side}`} transform={eyeTransform(c, look.eyeScaleY) ?? undefined}>
      <g data-part={`open-${side}`} display={look.eyes === 'open' ? undefined : 'none'}>
        <circle cx={c.x} cy={c.y} r={e.discR} fill={color} />
        {/* A pupila fica em volta da origem: o controlador só troca o transform (olhar, crescer, encolher). */}
        <g data-part={`pupil-${side}`} transform={pupilTransform(c, look.pupil, look.pupilScale)}>
          <circle r={e.pupilR} fill={pupilColor(variant)} />
        </g>
      </g>
      <path data-part={`arc-${side}`} d={LIDS[variant][side]} fill={color} display={look.eyes === 'arc' ? undefined : 'none'} />
      <path
        data-part={`line-${side}`}
        d={`M${fmt(c.x - e.lineHalf)} ${fmt(c.y + 1)}H${fmt(c.x + e.lineHalf)}`}
        fill="none"
        stroke={color}
        strokeWidth={e.lineWidth}
        strokeLinecap="round"
        display={look.eyes === 'line' ? undefined : 'none'}
      />
    </g>
  )
}
