import { motion, useReducedMotionConfig } from 'motion/react'
import { useEffect, useId, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import type { IrisState } from '../lib/iris'
import { EASE } from '../lib/motion'

interface Props {
  /** O que a Mira está fazendo (veja `IrisState`). Sem estado, repouso. */
  state?: IrisState
  /** Lado em px: 28 (avatar no chat), 52–56 (botão flutuante), 96–120 (modo voz). */
  size?: number
  /** Volume da voz, de 0 a 1, enquanto grava (ouvindo). */
  level?: number
  /** Avisos abertos, no ponto âmbar (tem algo para você). Sem número, o ponto aparece sozinho. */
  count?: number
  /** Muda quando o dono troca de tela: em repouso, a pupila "olha" para o conteúdo novo e volta. */
  lookKey?: string
  className?: string
}

const LOOPING: ReadonlySet<IrisState> = new Set<IrisState>(['thinking', 'acting', 'listening'])

// O centro do olho e a pupila do logo, um pouco para cima e para a direita (web/src/components/Logo.tsx).
const C = 32
const PUPIL = { x: 35.2, y: 29.2 }
// Arco fino do "agindo": um quarto e pouco da volta.
const ARC_R = 21
const ARC_LENGTH = 2 * Math.PI * ARC_R

/** Uma volta inteira, sem parar, em volta do centro do olho. */
function Spin({ seconds, children }: { seconds: number; children: ReactNode }) {
  return (
    <motion.g animate={{ rotate: 360 }} transition={{ duration: seconds, ease: 'linear', repeat: Infinity }}>
      {/* Ocupa o quadro inteiro: o giro acontece em volta do centro do olho, não do desenho de dentro. */}
      <rect width="64" height="64" fill="none" />
      {children}
    </motion.g>
  )
}

/**
 * A Íris: o olho do logo da Mira ganhando vida. Um círculo com a aurora azul → verde dentro, o anel branco e a pupila.
 * É decoração (`aria-hidden`): quem usa diz o estado em texto (veja `irisText`). Nada se move sozinho em repouso;
 * os laços (ouvindo, pensando, agindo) só rodam enquanto a Mira trabalha, e com "menos movimento" ela fica parada.
 * Parada, ela é só um desenho (sem nenhuma animação montada): pode haver muitas na conversa sem custo.
 */
export function MiraOrb({ state = 'idle', size = 28, level = 0, count = 0, lookKey, className = '' }: Props) {
  // Id próprio por instância: um degradê dentro de algo escondido não pinta as outras cópias. Só letras e números,
  // para caber em `url(#…)`.
  const id = `iris${useId().replace(/[^a-zA-Z0-9]/g, '')}`
  const still = useReducedMotionConfig() ?? false
  const moving = !still && LOOPING.has(state)
  const pulse = useArrivalPulse(state === 'attention' ? count : 0)
  const idleEye = state === 'idle' || state === 'attention' || state === 'error'
  // A olhada vira uma animação nova a cada troca de tela; com menos movimento, ou fora do repouso, não há olhada.
  const glance = idleEye && !still && lookKey !== undefined ? lookKey : undefined

  const dot = state === 'attention'
  const badge = count > 9 ? '9+' : count > 0 ? String(count) : ''
  const big = size >= 44
  const face = `block h-full w-full rounded-full ${state === 'error' ? 'opacity-70 grayscale' : ''}`

  const aurora = (
    <>
      <circle cx="15" cy="16" r="22" fill={`url(#${id}-sky)`} />
      <circle cx="47" cy="15" r="15" fill={`url(#${id}-teal)`} />
      <circle cx="50" cy="48" r="24" fill={`url(#${id}-green)`} />
      <circle cx="17" cy="51" r="10" fill={`url(#${id}-lime)`} />
    </>
  )

  const drawing = (
    <svg viewBox="0 0 64 64" width={size} height={size} className="block">
      <defs>
        <clipPath id={`${id}-clip`}>
          <circle cx={C} cy={C} r={32} />
        </clipPath>
        <linearGradient id={`${id}-base`} x1="0" y1="0" x2="64" y2="64" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#38BDF8" />
          <stop offset=".42" stopColor="#2563EB" />
          <stop offset=".75" stopColor="#14B8A6" />
          <stop offset="1" stopColor="#10B981" />
        </linearGradient>
        <Glow id={`${id}-sky`} color="#38BDF8" opacity={0.9} />
        <Glow id={`${id}-teal`} color="#14B8A6" opacity={0.8} />
        <Glow id={`${id}-green`} color="#10B981" opacity={0.85} />
        <Glow id={`${id}-lime`} color="#A3E635" opacity={0.35} />
      </defs>

      {/* A aurora dentro do círculo. Pensando, ela gira devagar (uma volta a cada 12 s). */}
      <g clipPath={`url(#${id}-clip)`}>
        <circle cx={C} cy={C} r={32} fill={`url(#${id}-base)`} />
        {state === 'thinking' && !still ? <Spin seconds={12}>{aurora}</Spin> : <g>{aurora}</g>}
      </g>

      {/* O anel branco da íris, como no logo. */}
      <circle cx={C} cy={C} r={14} fill="none" stroke="#fff" strokeWidth={4.5} />

      {state === 'done' ? <Check animate={!still} /> : <Pupil state={state} still={still} glance={glance} />}

      {/* Agindo: um anel fino de progresso em volta da íris (o anel inteiro e parado, com menos movimento). */}
      {state === 'acting' &&
        (still ? (
          <circle cx={C} cy={C} r={ARC_R} fill="none" stroke="#fff" strokeOpacity={0.7} strokeWidth={2.5} />
        ) : (
          <Spin seconds={1.2}>
            <circle
              cx={C}
              cy={C}
              r={ARC_R}
              fill="none"
              stroke="#fff"
              strokeOpacity={0.95}
              strokeWidth={2.5}
              strokeLinecap="round"
              strokeDasharray={`${ARC_LENGTH * 0.28} ${ARC_LENGTH}`}
            />
          </Spin>
        ))}
    </svg>
  )

  return (
    <span
      aria-hidden="true"
      data-iris={state}
      data-iris-motion={moving ? 'loop' : 'still'}
      className={`relative inline-flex shrink-0 rounded-full ${className}`}
      style={{ width: size, height: size }}
    >
      {/* Chegou algo: um anel se abre uma vez a partir da Íris (até 1,2 s). Com menos movimento, fica só o ponto. */}
      {dot && !still && pulse > 0 && (
        <motion.span
          key={pulse}
          className="absolute inset-0 rounded-full ring-2 ring-amber-500"
          initial={{ scale: 1, opacity: 0.6 }}
          animate={{ scale: 1.6, opacity: 0 }}
          transition={{ duration: 1.2, ease: EASE }}
        />
      )}

      {/* Ouvindo: a Íris cresce com a voz (até 10%). Com menos movimento, o tamanho fica fixo e só o tempo corre. */}
      {state === 'listening' && !still ? (
        <motion.span
          className={face}
          animate={{ scale: 1 + 0.1 * Math.min(1, Math.max(0, level)) }}
          transition={{ duration: 0.12, ease: 'linear' }}
        >
          {drawing}
        </motion.span>
      ) : (
        <span className={face}>{drawing}</span>
      )}

      {/* O ponto âmbar com o número de avisos (o mesmo da pílula "De olho"). */}
      {dot && (
        <span
          className={`absolute -right-0.5 -top-0.5 flex items-center justify-center rounded-full bg-amber-700 font-semibold leading-none text-white ring-2 ring-white ${
            badge && big ? 'h-5 min-w-5 px-1 text-[11px]' : big ? 'h-3.5 w-3.5' : 'h-2.5 w-2.5'
          }`}
        >
          {big ? badge : null}
        </span>
      )}
    </span>
  )
}

function Glow({ id, color, opacity }: { id: string; color: string; opacity: number }) {
  return (
    <radialGradient id={id}>
      <stop offset="0" stopColor={color} stopOpacity={opacity} />
      <stop offset="1" stopColor={color} stopOpacity={0} />
    </radialGradient>
  )
}

/**
 * A pupila. Em repouso, como no logo; ao trocar de tela, "olha" para o conteúdo (300 ms), espera e volta. Pensando,
 * fica menor e dá voltas lentas (uma a cada 2,4 s). Ouvindo, vai para o centro e se abre.
 */
function Pupil({ state, still, glance }: { state: IrisState; still: boolean; glance?: string }) {
  if (state === 'listening') {
    return (
      <g>
        <circle cx={C} cy={C} r={6.4} fill="#fff" />
        <circle cx={30.3} cy={30.1} r={1.8} fill="#1D4ED8" />
      </g>
    )
  }
  if (state === 'thinking') {
    const small = (
      <>
        <circle cx={35.6} cy={28.6} r={4.2} fill="#fff" />
        <circle cx={34.3} cy={27.3} r={1.3} fill="#1D4ED8" />
      </>
    )
    return still ? <g>{small}</g> : <Spin seconds={2.4}>{small}</Spin>
  }
  const rest = (
    <>
      <circle cx={PUPIL.x} cy={PUPIL.y} r={5.4} fill="#fff" />
      <circle cx={33.4} cy={27.4} r={1.6} fill="#1D4ED8" />
    </>
  )
  if (glance === undefined) return <g>{rest}</g>
  return (
    // Uma olhada por troca de tela (a chave nova recomeça a animação). Para baixo e para a esquerda: é para lá que fica
    // a tela, vista do canto da Íris.
    <motion.g
      key={glance}
      initial={{ x: 0, y: 0 }}
      animate={{ x: [0, -4, -4, 0], y: [0, 2.5, 2.5, 0] }}
      transition={{ duration: 0.9, times: [0, 0.33, 0.66, 1], ease: EASE }}
    >
      {rest}
    </motion.g>
  )
}

/** Feito: o olho fecha num ✓ verde por um instante. Com menos movimento, a troca é direta. */
function Check({ animate }: { animate: boolean }) {
  const mark = {
    d: 'M25.6 32.6l4.4 4.4 8.6-9',
    fill: 'none',
    stroke: '#059669',
    strokeWidth: 3.6,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
  }
  return (
    <g>
      <circle cx={C} cy={C} r={12.5} fill="#fff" />
      {animate ? (
        <motion.path {...mark} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 0.3, ease: EASE }} />
      ) : (
        <path {...mark} />
      )}
    </g>
  )
}

/** Cada vez que o número sobe (chegou um aviso), um pulso novo; o primeiro número também conta. */
function useArrivalPulse(count: number): number {
  const [pulse, setPulse] = useState(0)
  const last = useRef(0)
  useEffect(() => {
    if (count > last.current) setPulse((p) => p + 1)
    last.current = count
  }, [count])
  return pulse
}
