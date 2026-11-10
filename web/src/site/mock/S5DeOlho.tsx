import { AnimatePresence, m } from 'motion/react'
import { useCallback, useEffect, useId, useRef, useState } from 'react'
import { EASE } from '../../lib/motion'
import { APP_MUTED, BTN_PRIMARY, BTN_SECONDARY } from './classes'
import { GhostPointer, SceneFrame } from './SceneFrame'
import { IDLE_GHOST_MS, S5_STEPS, S5_TEXT } from './scripts'
import { LookButton, NoticeDoneLook, NoticePanelLook, NoticeRowLook } from './ui'
import { useIdleAction, useScene } from './useScene'
import type { SceneOptions } from './useScene'

/**
 * S5 · De olho, sexta, 13 nov, 9h (docs/MIRA_SITE.md, seção 9.7): o painel de avisos do Início com os dois avisos de
 * verdade do app (a conta a pagar que chegou na hora e a proposta esperando o ok). A cena espera a pessoa: "Feito" e
 * "Adiar" (com os horários exatos) funcionam no exemplo; sem toque em 6 s com a cena à vista, o ponteiro fantasma
 * aperta "Feito" (nunca com menos movimento).
 */

const strong = `${BTN_PRIMARY} min-h-11 px-4 text-sm`
const soft = `${BTN_SECONDARY} min-h-11 px-4 text-sm`
const rowMotion = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.3, ease: EASE } },
  exit: { opacity: 0, x: 24, transition: { duration: 0.2, ease: EASE } },
}

type Bill = { state: 'open' } | { state: 'settled'; text: string }
type Ghost = 'idle' | 'moving' | 'pressing'

export function S5DeOlho(props: SceneOptions = {}) {
  const [bill, setBill] = useState<Bill>({ state: 'open' })
  const [snoozing, setSnoozing] = useState(false)
  const [proposal, setProposal] = useState(false)
  const [touched, setTouched] = useState(false)
  const [ghost, setGhost] = useState<Ghost>('idle')
  const [status, setStatus] = useState('')
  const reset = useCallback(() => {
    setBill({ state: 'open' })
    setSnoozing(false)
    setProposal(false)
    setTouched(false)
    setGhost('idle')
    setStatus('')
  }, [])
  const scene = useScene(S5_STEPS, { ...props, onReset: reset })
  const { has } = scene
  const body = useRef<HTMLDivElement>(null)
  const receipt = useRef<HTMLDivElement>(null)
  const optionsId = `${useId()}-adiar`
  const live = scene.hydrated && scene.finished
  const open = bill.state === 'open'

  // A região `status` só fala o que a pessoa fez (o "Feito" do ponteiro fantasma é demonstração: não fala nada).
  const settle = useCallback((text: string, announce = true) => {
    setBill({ state: 'settled', text })
    setSnoozing(false)
    if (announce) setStatus(text)
  }, [])

  // O recibo recebe o foco quando a decisão foi da pessoa (o botão tocado sumiu).
  useEffect(() => {
    if (bill.state === 'settled' && touched) receipt.current?.focus({ preventScroll: true })
  }, [bill, touched])

  // A cena espera; sem toque, o ponteiro fantasma faz "Feito".
  useIdleAction(live && scene.inView && !scene.reduced && open && !touched && ghost === 'idle', IDLE_GHOST_MS, () =>
    setGhost('moving'),
  )
  useEffect(() => {
    if (ghost === 'idle') return
    const timer = setTimeout(
      () => {
        if (ghost === 'moving') setGhost('pressing')
        else {
          setGhost('idle')
          settle(S5_TEXT.bill.done, false)
        }
      },
      ghost === 'moving' ? 700 : 160,
    )
    return () => clearTimeout(timer)
  }, [ghost, settle])

  const act = (fn: () => void) => () => {
    setTouched(true)
    setGhost('idle')
    fn()
  }

  return (
    <SceneFrame
      screen={S5_TEXT.screen}
      caption={S5_TEXT.caption}
      status={status}
      time={scene.time}
      playing={scene.playing}
      onReplay={live && !scene.reduced ? scene.replay : null}
      replayLabel="Ver de novo: os avisos"
      bodyRef={body}
      sceneRef={scene.ref}
      overlay={
        ghost !== 'idle' ? <GhostPointer target="done" pressing={ghost === 'pressing'} container={body} layoutKey={ghost} /> : null
      }
    >
      <m.div
        hidden={!has('panel')}
        className="flex h-full flex-col justify-start"
        initial={false}
        animate={has('panel') ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }}
        transition={{ duration: 0.35, ease: EASE }}
      >
        {/* A saudação do Início do app ("Oi, <nome>! Como posso ajudar?"), menor, para caber na moldura. */}
        <p className="mb-4 mt-2 text-center text-[20px] font-bold leading-tight tracking-tight text-[#0B1530]">
          Oi, Paula! Como posso ajudar?
        </p>
        <NoticePanelLook status={S5_TEXT.status}>
          <AnimatePresence initial={false} mode="popLayout">
            {open ? (
              <m.li key="bill" hidden={!has('billNotice')} {...rowMotion}>
                <NoticeRowLook kind="payable" title={S5_TEXT.bill.title} body={S5_TEXT.bill.body}>
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    <LookButton
                      className={`${strong} ${ghost === 'pressing' ? 'scale-[.96]' : ''}`}
                      ghost="done"
                      onClick={live ? act(() => settle(S5_TEXT.bill.done)) : undefined}
                      label={`Feito: ${S5_TEXT.bill.title} (exemplo)`}
                    >
                      Feito
                    </LookButton>
                    <LookButton
                      className={soft}
                      onClick={live ? act(() => setSnoozing((v) => !v)) : undefined}
                      label={`Adiar: ${S5_TEXT.bill.title} (exemplo)`}
                      expanded={live ? snoozing : undefined}
                      controls={live ? optionsId : undefined}
                    >
                      Adiar
                    </LookButton>
                  </div>
                  <div id={optionsId} hidden={!snoozing} className="mt-3">
                    {snoozing ? (
                      <ul aria-label={`Quando eu te lembro de novo de “${S5_TEXT.bill.title}” (exemplo)`} className="flex flex-col gap-1.5">
                        {S5_TEXT.snooze.map((option) => (
                          <li key={option.id}>
                            <button
                              type="button"
                              onClick={act(() => settle(option.receipt))}
                              aria-label={`${option.label} (exemplo)`}
                              className={`${soft} w-full justify-start`}
                            >
                              {option.label}
                            </button>
                          </li>
                        ))}
                      </ul>
                    ) : null}
                  </div>
                </NoticeRowLook>
              </m.li>
            ) : (
              <m.li key="settled" {...rowMotion}>
                <div ref={receipt} tabIndex={-1} className="outline-none">
                  <NoticeDoneLook text={bill.text} />
                </div>
              </m.li>
            )}
            <m.li key="proposal" hidden={!has('proposalNotice')} {...rowMotion}>
              <NoticeRowLook kind="warning" title={S5_TEXT.proposal.title} body={S5_TEXT.proposal.body}>
                <LookButton
                  className={`${soft} mt-2.5`}
                  onClick={
                    live
                      ? act(() => {
                          setProposal(true)
                          setStatus(S5_TEXT.proposal.result)
                        })
                      : undefined
                  }
                  label={`${S5_TEXT.proposal.action} (exemplo)`}
                >
                  {S5_TEXT.proposal.action}
                </LookButton>
                {proposal ? <p className={`mt-2 text-sm ${APP_MUTED}`}>{S5_TEXT.proposal.result}</p> : null}
              </NoticeRowLook>
            </m.li>
          </AnimatePresence>
        </NoticePanelLook>
      </m.div>
    </SceneFrame>
  )
}
