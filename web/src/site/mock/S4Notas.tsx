import { m } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { EASE } from '../../lib/motion'
import { CHIP } from '../sections/kit/tw'
import { APP_MUTED, BTN_PRIMARY, PILL_PRIMARY, PILL_SECONDARY } from './classes'
import { GhostPointer, SceneFrame } from './SceneFrame'
import { PACKING_MS, S4_STEPS, S4_TEXT } from './scripts'
import type { DocumentLook, FieldLook } from './ui'
import { DocumentsMonthLook, DownloadIcon, LookButton, ReviewSheetLook } from './ui'
import { useScene } from './useScene'
import type { SceneOptions } from './useScene'

/**
 * S4 · Notas, o fluxo de verdade do app (docs/MIRA_SITE.md, seção 9.6): o XML é lido na hora; a foto passa pela IA e
 * volta com um campo marcado "Confira", que precisa do ok antes de guardar (como no app); cada nota guardada entra no
 * resumo do mês. No fim, a interação de verdade: "Baixar para o contador" monta o pacote (nada é baixado). Nenhum CNPJ
 * e nenhum nome de arquivo do pacote na tela.
 */

const sheetMotion = { duration: 0.3, ease: EASE }

function xmlFields(): FieldLook[] {
  const x = S4_TEXT.xml
  return [
    { label: 'Emitente', value: x.issuer },
    { label: 'Número', value: x.number },
    { label: 'Data', value: x.date },
    { label: 'Valor', value: x.total },
  ]
}

function photoFields(flagged: boolean): FieldLook[] {
  const p = S4_TEXT.photo
  return [
    { label: 'Emitente', value: p.issuer },
    { label: 'Número', value: p.number },
    { label: 'Data', value: p.date },
    { label: 'Valor', value: p.total, flag: flagged ? p.flag : undefined },
  ]
}

type Packing = 'idle' | 'packing' | 'done'

export function S4Notas(props: SceneOptions = {}) {
  const [packing, setPacking] = useState<Packing>('idle')
  const reset = useCallback(() => setPacking('idle'), [])
  const scene = useScene(S4_STEPS, { ...props, onReset: reset })
  const { has } = scene
  const body = useRef<HTMLDivElement>(null)
  const live = scene.hydrated && scene.finished

  useEffect(() => {
    if (packing !== 'packing') return
    const timer = setTimeout(() => setPacking('done'), PACKING_MS)
    return () => clearTimeout(timer)
  }, [packing])

  const documents: DocumentLook[] = [S4_TEXT.first]
  if (has('closeXml')) documents.push({ issuer: S4_TEXT.xml.issuer, detail: S4_TEXT.xml.detail, total: S4_TEXT.xml.total })
  if (has('closePhoto')) {
    documents.push({ issuer: S4_TEXT.photo.issuer, detail: S4_TEXT.photo.detail, total: S4_TEXT.photo.total })
  }
  const summary = S4_TEXT.summaries[has('closePhoto') ? 2 : has('closeXml') ? 1 : 0]

  const xmlOpen = has('xmlDrop') && !has('closeXml')
  const photoOpen = has('photoDrop') && !has('closePhoto')
  const reading = photoOpen && !has('photoRead')
  const flagged = photoOpen && !has('check')

  // O ponteiro fantasma fica no alvo do passo em que vai até ele até o passo seguinte ao aperto.
  const xmlGhost = has('ghostSaveXml') && !has('closeXml')
  const checkGhost = has('ghostCheck') && !has('ghostSavePhoto')
  const photoGhost = has('ghostSavePhoto') && !has('closePhoto')
  const ghost = xmlGhost || photoGhost ? 'save' : checkGhost ? 'check' : null
  const pressing = xmlGhost ? has('saveXml') : checkGhost ? has('check') : photoGhost ? has('savePhoto') : false

  const dropping = (has('xmlDrop') && !has('ghostSaveXml') && S4_TEXT.xml.file) || (has('photoDrop') && !has('photoRead') && S4_TEXT.photo.file)

  const saveButtons = (saved: boolean, blocked: boolean) => (
    <span aria-hidden="true" className="flex w-full flex-wrap items-center gap-2">
      <span
        data-ghost="save"
        className={`${PILL_PRIMARY} pointer-events-none flex-1 sm:flex-none ${blocked ? 'bg-slate-200 text-slate-400' : ''} ${
          saved ? 'scale-[.96]' : ''
        }`}
      >
        {S4_TEXT.save}
      </span>
      <span className={`${PILL_SECONDARY} pointer-events-none flex-1 sm:flex-none`}>{S4_TEXT.dontSave}</span>
    </span>
  )

  const download = (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        {/* Fica sendo um botão do começo ao fim (o foco não se perde); tocar de novo monta de novo. */}
        <LookButton
          className={`${BTN_PRIMARY} min-h-11 px-5 text-sm ${has('ready') ? 'ring-4 ring-[#2563EB]/20' : ''}`}
          onClick={live ? () => setPacking('packing') : undefined}
          label={`${packing === 'packing' ? S4_TEXT.packing : S4_TEXT.download} (exemplo)`}
        >
          <DownloadIcon />
          {packing === 'packing' ? S4_TEXT.packing : S4_TEXT.download}
        </LookButton>
        {packing === 'done' ? <span className={`${CHIP.label} normal-case tracking-normal`}>{S4_TEXT.packageDone}</span> : null}
      </div>
      <p className={`text-xs ${APP_MUTED}`}>{S4_TEXT.packageHint}</p>
    </div>
  )

  return (
    <SceneFrame
      screen={S4_TEXT.screen}
      badge={S4_TEXT.badge}
      caption={S4_TEXT.caption}
      status={packing === 'done' ? S4_TEXT.packageDone : packing === 'packing' ? S4_TEXT.packing : ''}
      time={scene.time}
      playing={scene.playing}
      onReplay={live && !scene.reduced ? scene.replay : null}
      replayLabel="Ver de novo: as notas"
      bodyRef={body}
      sceneRef={scene.ref}
      overlay={
        <>
          {dropping ? (
            <m.span
              aria-hidden="true"
              key={dropping}
              className={`${CHIP.example} absolute right-4 top-3 z-20 normal-case tracking-normal shadow-sm`}
              initial={{ opacity: 0, y: -16 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3, ease: EASE }}
            >
              {dropping}
            </m.span>
          ) : null}
          {scene.playing ? (
            <GhostPointer target={ghost} pressing={pressing} container={body} layoutKey={scene.step} />
          ) : null}
        </>
      }
    >
      <div className="flex h-full flex-col justify-start">
        <DocumentsMonthLook title={S4_TEXT.card} summary={summary} documents={documents} download={download} />
      </div>

      {/* A folha da nota, por cima do cartão (sobe de baixo, como no app). */}
      <m.div
        className="absolute inset-x-0 bottom-0 z-10"
        hidden={!xmlOpen && !photoOpen}
        initial={false}
        animate={{ y: xmlOpen || photoOpen ? '0%' : '110%' }}
        transition={sheetMotion}
      >
        {xmlOpen ? (
          <ReviewSheetLook
            title={has('saveXml') ? S4_TEXT.saved : S4_TEXT.review}
            readFrom={S4_TEXT.xml.readFrom}
            fields={xmlFields()}
            footer={S4_TEXT.nothingPending}
          >
            <span className={`${CHIP.label} mb-1`}>{S4_TEXT.xml.chip}</span>
            {saveButtons(has('saveXml'), false)}
          </ReviewSheetLook>
        ) : photoOpen && reading ? (
          <div className="rounded-t-[24px] bg-white px-4 pb-6 pt-4 ring-1 ring-black/10">
            <p className={`flex items-center gap-2 text-sm font-medium ${APP_MUTED}`}>
              <span aria-hidden="true" className="flex items-center gap-1">
                {[0, 1, 2].map((i) => (
                  <span key={i} className="h-1.5 w-1.5 rounded-full bg-[#2563EB]" style={{ opacity: 0.4 + i * 0.3 }} />
                ))}
              </span>
              {S4_TEXT.reading}
            </p>
          </div>
        ) : photoOpen ? (
          <ReviewSheetLook
            title={has('savePhoto') ? S4_TEXT.saved : S4_TEXT.review}
            readFrom={S4_TEXT.photo.readFrom}
            fields={photoFields(flagged)}
            flagActions={
              <span aria-hidden="true" className="flex flex-wrap gap-2">
                <span data-ghost="check" className={`${PILL_SECONDARY} pointer-events-none bg-white`}>
                  {S4_TEXT.checkOk}
                </span>
                <span className={`${PILL_SECONDARY} pointer-events-none bg-white`}>{S4_TEXT.correct}</span>
              </span>
            }
            footer={flagged ? S4_TEXT.pendingOne : S4_TEXT.nothingPending}
          >
            <span className={`${CHIP.label} mb-1`}>{S4_TEXT.photo.chip}</span>
            {saveButtons(has('savePhoto'), flagged)}
          </ReviewSheetLook>
        ) : null}
      </m.div>
    </SceneFrame>
  )
}
