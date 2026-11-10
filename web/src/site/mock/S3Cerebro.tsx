import { m } from 'motion/react'
import { useCallback, useMemo, useRef, useState } from 'react'
import { EASE } from '../../lib/motion'
import { AppearItem } from './Appear'
import { APP_MUTED, BTN_SECONDARY, PILL_PRIMARY, PILL_SECONDARY, TEXT_LOOK } from './classes'
import { GhostPointer, SceneFrame } from './SceneFrame'
import { PERSONA, S3_ROW_STAGGER_MS, S3_STEPS, S3_TEXT } from './scripts'
import {
  AgentRow,
  AgentText,
  BrainLayerLook,
  GapLineLook,
  LookButton,
  OwnerBubble,
  ProposalCardLook,
  ReceiptLine,
} from './ui'
import { useScene, useSceneValue } from './useScene'
import type { SceneOptions } from './useScene'

/**
 * S3 · Cérebro, a bola de neve (docs/MIRA_SITE.md, seção 9.5): a dona manda o site, {nome} pede o ok para ler, lê e
 * guarda; a moldura desliza para o Cérebro, onde cada informação mostra de onde veio (inclusive o horário que a dona
 * contou na conversa da S1). No fim, a interação de verdade: "Me contar", na linha do que falta.
 */

const ROWS_FROM = S3_STEPS.find((s) => s.do === 'rows')?.at ?? 0
const FACTS = S3_TEXT.identity.length + S3_TEXT.finance.length
const slide = { duration: 0.25, ease: EASE }

export function S3Cerebro(props: SceneOptions = {}) {
  const [taught, setTaught] = useState(false)
  const reset = useCallback(() => setTaught(false), [])
  const scene = useScene(S3_STEPS, { ...props, onReset: reset })
  const { has } = scene
  const body = useRef<HTMLDivElement>(null)
  const live = scene.hydrated && scene.finished
  const brain = has('brain')
  const rows = useSceneValue(scene.time, (t) =>
    has('end') ? FACTS : has('rows') ? Math.min(FACTS, Math.floor((t - ROWS_FROM) / S3_ROW_STAGGER_MS) + 1) : 0,
  )
  const phase = has('receipt') ? 'accepted' : has('accept') ? 'busy' : 'open'
  const receipt = useMemo(
    () => (
      <div className="flex flex-wrap items-center gap-x-3 pt-1">
        <ReceiptLine text={S3_TEXT.proposal.receipt} detail={S3_TEXT.proposal.detail} />
        <span aria-hidden="true" className={`${TEXT_LOOK} text-sm`}>
          {S3_TEXT.proposal.link}
        </span>
      </div>
    ),
    [],
  )

  return (
    <SceneFrame
      screen={brain ? 'Cérebro' : 'Conversa'}
      caption={S3_TEXT.caption}
      status={taught ? S3_TEXT.teachResult : ''}
      time={scene.time}
      playing={scene.playing}
      onReplay={live && !scene.reduced ? scene.replay : null}
      replayLabel="Ver de novo: o Cérebro"
      bodyRef={body}
      sceneRef={scene.ref}
      overlay={
        scene.playing ? (
          <GhostPointer
            target={has('ghostAccept') && !has('receipt') ? 'accept' : null}
            pressing={has('accept')}
            container={body}
            layoutKey={scene.step}
          />
        ) : null
      }
    >
      {/* A conversa: sai pela esquerda quando a moldura vai para o Cérebro. */}
      <m.div
        className="absolute inset-0 flex flex-col justify-end px-3 pb-3 pt-4 md:px-4 md:pb-4"
        initial={false}
        animate={{ x: brain ? '-104%' : '0%' }}
        transition={slide}
      >
        <ol aria-label="Conversa de exemplo" className="flex flex-col gap-4">
          <AppearItem show={has('ask')}>
            <OwnerBubble who={PERSONA.name}>{S3_TEXT.ask}</OwnerBubble>
          </AppearItem>
          <AppearItem show={has('card')}>
            <AgentRow>
              <AgentText>{S3_TEXT.reply}</AgentText>
              <ProposalCardLook
                title={S3_TEXT.proposal.title}
                detail={S3_TEXT.proposal.detail}
                stake={S3_TEXT.proposal.stake}
                working={S3_TEXT.proposal.working}
                phase={phase}
                receipt={receipt}
                actions={
                  <span aria-hidden="true" className="flex flex-wrap items-center gap-2">
                    <span
                      data-ghost="accept"
                      className={`${PILL_PRIMARY} pointer-events-none flex-1 sm:flex-none ${has('accept') ? 'scale-[.96]' : ''}`}
                    >
                      Pode fazer
                    </span>
                    <span className={`${PILL_SECONDARY} pointer-events-none flex-1 sm:flex-none`}>Agora não</span>
                  </span>
                }
              />
            </AgentRow>
          </AppearItem>
        </ol>
      </m.div>

      {/* O Cérebro: entra pela direita, com as linhas uma a uma. É o topo da tela do app: no celular, o fim some
          num degradê, como uma página que continua. */}
      <m.div
        className="absolute inset-0 flex flex-col gap-3 overflow-hidden px-3 pb-3 pt-4 [mask-image:linear-gradient(to_bottom,#000_86%,transparent)] md:px-4 md:pb-4"
        initial={false}
        animate={{ x: brain ? '0%' : '104%' }}
        transition={slide}
      >
        <GapLineLook text={S3_TEXT.gap}>
          <LookButton
            className={`${BTN_SECONDARY} min-h-11 px-5 text-sm ${live ? 'ring-2 ring-[#2563EB]/30' : ''}`}
            onClick={live ? () => setTaught(true) : undefined}
            label="Me contar (exemplo)"
          >
            {S3_TEXT.teach}
          </LookButton>
        </GapLineLook>
        {taught ? <p className={`-mt-1 px-1 text-sm ${APP_MUTED}`}>{S3_TEXT.teachResult}</p> : null}
        <BrainLayerLook layer="identity" facts={S3_TEXT.identity} shown={Math.min(rows, S3_TEXT.identity.length)} />
        <BrainLayerLook layer="finance" facts={S3_TEXT.finance} shown={Math.max(0, rows - S3_TEXT.identity.length)} />
      </m.div>
    </SceneFrame>
  )
}
