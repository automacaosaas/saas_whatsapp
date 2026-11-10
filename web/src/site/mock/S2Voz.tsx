import { useCallback, useMemo, useRef, useState } from 'react'
import { fill } from '../brand'
import { AppearBlock, AppearItem } from './Appear'
import { REAL_ACTION, TEXT_BUTTON, TEXT_LOOK } from './classes'
import { GhostPointer, SceneFrame } from './SceneFrame'
import { COMPOSER_PLACEHOLDER, PERSONA, S2_TEXT, buildS2, clockText } from './scripts'
import type { ComposerMode } from './ui'
import { AgentRow, AgentText, ComposerLook, LookButton, OwnerBubble, ReceiptLine, ThinkingRow, VoiceMarkLook } from './ui'
import { useScene, useSceneValue } from './useScene'
import type { SceneOptions } from './useScene'

/**
 * S2 · Voz (docs/MIRA_SITE.md, seção 9.4): a dona grava um áudio (o relógio vai de 0:00 até a duração do áudio do
 * teste, em 2×), a caixa entende, a mensagem entra marcada "por voz" e vira uma conta a pagar. No fim, a interação de
 * verdade: "Corrigir" devolve o texto à caixa, selecionado, com a frase do app.
 */

export function S2Voz(props: SceneOptions = {}) {
  const script = useMemo(() => buildS2(), [])
  const [correcting, setCorrecting] = useState(false)
  const reset = useCallback(() => setCorrecting(false), [])
  const scene = useScene(script.steps, { ...props, onReset: reset })
  const { has } = scene
  const body = useRef<HTMLDivElement>(null)
  const live = scene.hydrated && scene.finished

  const recording = has('record') && !has('sending')
  const span = script.recordTo - script.recordFrom
  const seconds = useSceneValue(scene.time, (t) =>
    recording ? Math.min(script.audioSeconds, Math.floor(((t - script.recordFrom) / span) * script.audioSeconds)) : 0,
  )
  const mode: ComposerMode = recording ? 'recording' : has('sending') && !has('bubble') ? 'sending' : 'text'

  const ghost = !has('record') ? 'mic' : has('ghostSend') && !has('bubble') ? 'send-audio' : null
  const pressing = ghost === 'mic' ? has('mic') : has('sending')

  return (
    <SceneFrame
      screen={S2_TEXT.screen}
      caption={script.caption}
      status={correcting ? S2_TEXT.check : ''}
      timeBar={script.timeBar}
      time={scene.time}
      playing={scene.playing}
      onReplay={live && !scene.reduced ? scene.replay : null}
      replayLabel="Ver de novo: o áudio"
      bodyRef={body}
      sceneRef={scene.ref}
      overlay={scene.playing ? <GhostPointer target={ghost} pressing={pressing} container={body} layoutKey={scene.step} /> : null}
      footer={
        <ComposerLook
          mode={mode}
          clock={clockText(seconds)}
          micGlow={has('mic') && !has('record')}
          text={correcting ? S2_TEXT.heard : ''}
          selected={correcting}
          hint={correcting ? S2_TEXT.check : undefined}
          placeholder={fill(COMPOSER_PLACEHOLDER)}
        />
      }
    >
      <ol aria-label="Conversa de exemplo" className="flex flex-col gap-4">
        <AppearItem show={has('bubble')}>
          <OwnerBubble
            who={PERSONA.name}
            after={
              <VoiceMarkLook
                correct={
                  <LookButton
                    className={`${TEXT_BUTTON} -my-3 px-1.5 text-xs font-semibold ${live ? REAL_ACTION : ''}`}
                    onClick={live ? () => setCorrecting(true) : undefined}
                    label="Corrigir (exemplo)"
                  >
                    Corrigir
                  </LookButton>
                }
              />
            }
          >
            {S2_TEXT.heard}
          </OwnerBubble>
        </AppearItem>
        <AppearItem show={has('think') && !has('reply')}>
          <ThinkingRow label={S2_TEXT.thinking} />
        </AppearItem>
        <AppearItem show={has('reply')}>
          <AgentRow>
            <AgentText>{S2_TEXT.reply}</AgentText>
            <AppearBlock show={has('reply')} className="mt-2">
              <ReceiptLine text={S2_TEXT.payable.receipt}>
                <span aria-hidden="true" className={TEXT_LOOK}>
                  Desfazer
                </span>
              </ReceiptLine>
            </AppearBlock>
          </AgentRow>
        </AppearItem>
      </ol>
    </SceneFrame>
  )
}
