import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { fill } from '../brand'
import { AppearBlock, AppearItem } from './Appear'
import { REAL_ACTION, TEXT_BUTTON, TEXT_LOOK } from './classes'
import { GhostPointer, SceneFrame } from './SceneFrame'
import { COMPOSER_PLACEHOLDER, PERSONA, S1_TEXT, buildS1 } from './scripts'
import { typedCount, typedText, typingSchedule } from './typing'
import { AgentRow, AgentText, ComposerLook, LookButton, OwnerBubble, ReceiptLine, ThinkingRow, UndoneLine } from './ui'
import { useScene, useSceneValue } from './useScene'
import type { SceneOptions } from './useScene'

/**
 * S1 · Conversa, a repetição do teste real (docs/MIRA_SITE.md, seção 9.3): a dona escreve um pedido com duas coisas,
 * {nome} pensa (a barra embaixo mostra os segundos do teste, em 2×) e responde com os dois recibos. No fim, a
 * interação de verdade: "Desfazer" no lembrete.
 */

const TYPING_SEED = 20261109
const TYPING_FROM = 300

export function S1Conversa(props: SceneOptions = {}) {
  const script = useMemo(() => buildS1(), [])
  const [undone, setUndone] = useState(false)
  const [status, setStatus] = useState('')
  const reset = useCallback(() => {
    setUndone(false)
    setStatus('')
  }, [])
  const scene = useScene(script.steps, { ...props, onReset: reset })
  const { has } = scene
  const body = useRef<HTMLDivElement>(null)
  const schedule = useMemo(() => typingSchedule(S1_TEXT.typed, TYPING_SEED, { maxMs: script.typingMaxMs }), [script])
  const typing = has('type') && !has('send')
  const count = useSceneValue(scene.time, (t) => (typing ? typedCount(schedule, t - TYPING_FROM) : 0))
  const live = scene.hydrated && scene.finished

  const undoneLine = useRef<HTMLParagraphElement>(null)
  useEffect(() => {
    if (undone) undoneLine.current?.focus({ preventScroll: true })
  }, [undone])

  const undo = () => {
    setUndone(true)
    setStatus(S1_TEXT.reminder.undone)
  }

  return (
    <SceneFrame
      screen={S1_TEXT.screen}
      caption={script.caption}
      status={status}
      timeBar={script.timeBar}
      time={scene.time}
      playing={scene.playing}
      onReplay={live && !scene.reduced ? scene.replay : null}
      replayLabel="Ver de novo: a conversa"
      bodyRef={body}
      sceneRef={scene.ref}
      overlay={
        <GhostPointer
          target={has('ghostSend') && !has('think') ? 'send' : null}
          pressing={has('send')}
          container={body}
          layoutKey={scene.step}
        />
      }
      footer={
        <ComposerLook text={typing ? typedText(S1_TEXT.typed, count) : ''} caret={typing} placeholder={fill(COMPOSER_PLACEHOLDER)} />
      }
    >
      <ol aria-label="Conversa de exemplo" className="flex flex-col gap-4">
        <AppearItem show={has('send')}>
          <OwnerBubble who={PERSONA.name}>{S1_TEXT.typed}</OwnerBubble>
        </AppearItem>
        <AppearItem show={has('think') && !has('reply')}>
          <ThinkingRow label={S1_TEXT.thinking} />
        </AppearItem>
        <AppearItem show={has('reply')}>
          <AgentRow>
            <AgentText>{fill(S1_TEXT.reply)}</AgentText>
            <div className="mt-2 flex flex-col">
              <AppearBlock show={has('receiptReminder')}>
                {undone ? (
                  <UndoneLine ref={undoneLine} text={S1_TEXT.reminder.undone} />
                ) : (
                  <ReceiptLine text={S1_TEXT.reminder.receipt}>
                    <LookButton
                      className={`${TEXT_BUTTON} ${live ? REAL_ACTION : ''}`}
                      onClick={live ? undo : undefined}
                      label="Desfazer (exemplo)"
                    >
                      Desfazer
                    </LookButton>
                  </ReceiptLine>
                )}
              </AppearBlock>
              <AppearBlock show={has('receiptNote')}>
                <ReceiptLine text={S1_TEXT.note.receipt}>
                  <span aria-hidden="true" className="flex gap-x-3">
                    <span className={TEXT_LOOK}>Corrigir</span>
                    <span className={TEXT_LOOK}>Desfazer</span>
                  </span>
                </ReceiptLine>
              </AppearBlock>
            </div>
          </AgentRow>
        </AppearItem>
      </ol>
    </SceneFrame>
  )
}
