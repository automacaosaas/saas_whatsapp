import { memo, useId } from 'react'
import type { CSSProperties, Ref } from 'react'
import {
  ANTENNA,
  EARS,
  EYE,
  EYE_CENTERS,
  EYE_GRADIENT,
  HEAD,
  HEAD_DOT_OPACITY,
  HEAD_DOT_R,
  HEAD_PATH,
  ROBOT_COLORS,
  ROBOT_VIEWBOX,
  SOLID,
  circlesPath,
  headDots,
  offsetQuad,
  quadPath,
} from './geometry'
import {
  RING_DASH,
  SOLID_RING_SCALE,
  THOUGHT_DOTS,
  eyeSpec,
  eyeTransform,
  fmt,
  mouthPaint,
  mouthPath,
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
  className?: string
  style?: CSSProperties
  ref?: Ref<SVGSVGElement>
}

// Os pontos não mudam: um caminho só para cada grupo, calculado uma vez.
const HEAD_DOTS_D = circlesPath(headDots, HEAD_DOT_R)
const EARS_D = circlesPath(EARS.dots, EARS.r)
const STEM_D = circlesPath(ANTENNA.stem, ANTENNA.stemR)
const SOLID_STEM_D = `M${SOLID.stem.from.x} ${SOLID.stem.from.y}L${SOLID.stem.to.x} ${SOLID.stem.to.y}`
const SOLID_RING_TRANSFORM = scaleAround({ x: HEAD.cx, y: HEAD.cy }, SOLID_RING_SCALE) ?? undefined
const BLUE = ROBOT_COLORS.logo[0]

/**
 * O robô da marca em SVG (docs/MIRA_SITE.md, seção 6), desenhado de `geometry.ts`: nítido em qualquer tamanho e igual
 * no servidor e no navegador. É só o desenho, sempre `aria-hidden`: quem usa dá o nome (o botão, o `role="img"`, o
 * texto ao lado). Nada se move aqui; o piscar, o olhar, a fala e os laços de cada estado vêm do `robotController`,
 * que acha as partes pelos ganchos `data-part`.
 *
 * - **pontos** (64 px ou mais): o contorno de 48 pontos, os olhos do logo com a aurora, a boca em tinta e a luz da
 *   antena. As posições são as mesmas que as partículas do herói usam (`ROBOT_PARTS`).
 * - **cheia** (menos de 64 px): a cabeça com o degradê do logo e o rosto em branco.
 */
export const RobotFace = memo(function RobotFace({
  size,
  variant: forced,
  state = 'idle',
  className,
  style,
  ref,
}: RobotFaceProps) {
  // Ids próprios por desenho (um degradê dentro de algo escondido não pinta as outras cópias); só letras e números.
  const uid = `robot${useId().replace(/[^a-zA-Z0-9]/g, '')}`
  const variant = forced ?? variantFor(size)
  const look = robotLook(state, variant)
  const paint = `${uid}-paint`
  const gray = `${uid}-gray`
  const tip = tipCircle(variant)
  const mouth = mouthPaint(look.mouth, variant)

  return (
    <svg
      ref={ref}
      data-robot=""
      data-variant={variant}
      data-state={state}
      viewBox={ROBOT_VIEWBOX}
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className={className}
      style={style}
    >
      <defs>
        {variant === 'dots' ? (
          // A aurora de cada olho, na diagonal do próprio disco.
          <linearGradient id={paint} x1="0" y1="0" x2="1" y2="1">
            {EYE_GRADIENT.map(([offset, color]) => (
              <stop key={offset} offset={offset} stopColor={color} />
            ))}
          </linearGradient>
        ) : (
          // O degradê do logo na cabeça inteira.
          <linearGradient id={paint} x1="0" y1="0" x2="1" y2="1">
            {ROBOT_COLORS.logo.map((color, i) => (
              <stop key={color} offset={i / (ROBOT_COLORS.logo.length - 1)} stopColor={color} />
            ))}
          </linearGradient>
        )}
        {/* "Não deu": o rosto acinzentado (o grayscale(.7) da seção 6.3). */}
        <filter id={gray} data-part="gray" colorInterpolationFilters="sRGB">
          <feColorMatrix type="saturate" values="0.3" />
        </filter>
      </defs>

      <g data-part="face" opacity={look.dim ? 0.75 : undefined} filter={look.dim ? `url(#${gray})` : undefined}>
        {variant === 'dots' ? (
          <>
            <path data-part="head" d={HEAD_DOTS_D} fill={ROBOT_COLORS.ink} fillOpacity={HEAD_DOT_OPACITY} />
            {/* Agindo: um arco de 2 px corre pelo contorno (28% dele). */}
            <path
              data-part="ring"
              d={HEAD_PATH}
              pathLength={100}
              fill="none"
              stroke={BLUE}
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
            <g data-part="ears" fill={SOLID.earColor}>
              {SOLID.ears.map((ear) => (
                <rect key={ear.x} x={ear.x} y={ear.y} width={ear.width} height={ear.height} rx={ear.r} />
              ))}
            </g>
            <path
              data-part="stem"
              d={SOLID_STEM_D}
              stroke={ROBOT_COLORS.ink}
              strokeWidth={SOLID.stem.width}
              strokeLinecap="round"
            />
          </>
        )}

        <Antenna tip={tip} look={look} />

        {variant === 'solid' && (
          <>
            <path data-part="head" d={HEAD_PATH} fill={`url(#${paint})`} />
            {/* Agindo: o arco corre por dentro da cabeça, em branco. */}
            <path
              data-part="ring"
              d={HEAD_PATH}
              transform={SOLID_RING_TRANSFORM}
              pathLength={100}
              fill="none"
              stroke={ROBOT_COLORS.white}
              strokeOpacity={0.9}
              strokeWidth={6}
              strokeLinecap="round"
              strokeDasharray={RING_DASH}
              display={look.ring ? undefined : 'none'}
            />
          </>
        )}

        <Eye side="left" variant={variant} look={look} paint={paint} />
        <Eye side="right" variant={variant} look={look} paint={paint} />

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

/** Um olho: o disco com a aurora (variante pontos), o anel com a pupila, o arco "^" e o traço reto. */
function Eye({
  side,
  variant,
  look,
  paint,
}: {
  side: 'left' | 'right'
  variant: RobotVariant
  look: RobotLook
  paint: string
}) {
  const c = EYE_CENTERS[side]
  const e = eyeSpec(variant)
  return (
    <g data-part={`eye-${side}`} transform={eyeTransform(c, look.eyeScaleY) ?? undefined}>
      {variant === 'dots' && <circle cx={c.x} cy={c.y} r={EYE.discR} fill={`url(#${paint})`} />}
      <g data-part={`open-${side}`} display={look.eyes === 'open' ? undefined : 'none'}>
        <circle cx={c.x} cy={c.y} r={e.ringR} fill="none" stroke={ROBOT_COLORS.white} strokeWidth={e.ringWidth} />
        {/* A pupila fica em volta da origem: o controlador só troca o transform (olhar, crescer, encolher). */}
        <g data-part={`pupil-${side}`} transform={pupilTransform(c, look.pupil, look.pupilScale)}>
          <circle r={e.pupilR} fill={ROBOT_COLORS.white} />
          <circle cx={e.glintOffset.x} cy={e.glintOffset.y} r={e.glintR} fill={ROBOT_COLORS.glint} />
        </g>
      </g>
      <path
        data-part={`arc-${side}`}
        d={quadPath(offsetQuad(e.arc, c.x, c.y))}
        fill="none"
        stroke={ROBOT_COLORS.white}
        strokeWidth={e.arcWidth}
        strokeLinecap="round"
        display={look.eyes === 'arc' ? undefined : 'none'}
      />
      <path
        data-part={`line-${side}`}
        d={`M${fmt(c.x - e.lineHalf)} ${fmt(c.y + 1)}H${fmt(c.x + e.lineHalf)}`}
        fill="none"
        stroke={ROBOT_COLORS.white}
        strokeWidth={e.arcWidth}
        strokeLinecap="round"
        display={look.eyes === 'line' ? undefined : 'none'}
      />
    </g>
  )
}
