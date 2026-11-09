import { ArrowLeft, Check, Copy, Download, LoaderCircle } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useId, useRef, useState, useSyncExternalStore } from 'react'
import { Link } from 'react-router-dom'
import { CAPTION_MAX, styles } from '../../lib/carousel'
import type { CarouselPatch, Slide } from '../../lib/types'
import { CarouselViewer } from './CarouselViewer'
import { Choices } from './Controls'
import { SaveSheet } from './SaveSheet'
import type { SaveRequest } from './SaveSheet'
import type { CarouselSaver, SaveState } from './saver'

interface Props {
  /** Rascunho e gravação do carrossel (guardados pela tela Criar, para sobreviver a fechar e reabrir). */
  saver: CarouselSaver
  company: string
}

/** Carrossel aberto: ver e editar as lâminas no lugar, trocar o estilo, salvar as imagens e copiar a legenda. */
export function CarouselEditor({ saver, company }: Props) {
  const captionId = useId()
  const { draft, state: save } = useSyncExternalStore(saver.subscribe, saver.getSnapshot)
  const [index, setIndex] = useState(0)
  const [saving, setSaving] = useState<SaveRequest | null>(null)
  const [sheetOpen, setSheetOpen] = useState(false)
  const [copied, setCopied] = useState(false)
  const jobs = useRef(0)
  const captionBox = useRef<HTMLTextAreaElement>(null)
  const total = draft.slides.length

  // Saindo do editor, o que ainda não foi salvo vai na hora (e, se falhar, o rascunho espera aqui quem reabrir).
  useEffect(() => () => saver.flush(), [saver])

  const change = (patch: CarouselPatch) => saver.change(patch)

  // Lê o rascunho do momento (não o da última pintura): duas edições seguidas não se atropelam.
  const changeSlide = (i: number, slide: Slide) =>
    change({ slides: saver.getSnapshot().draft.slides.map((s, j) => (j === i ? slide : s)) })

  const openSave = (indices: number[]) => {
    jobs.current += 1
    setSaving({ indices, job: jobs.current })
    setSheetOpen(true)
  }

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(draft.caption)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      // Sem acesso à área de transferência: a legenda fica selecionada para copiar à mão.
      captionBox.current?.select()
    }
  }

  // Uma coluna no celular (e no tablet, centralizada); no computador, lâminas de um lado e o resto do outro.
  const column = 'mx-auto w-full min-w-0 max-w-[420px] lg:mx-0'

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Link
          to="/criar"
          className="-ml-3 inline-flex min-h-11 items-center gap-1.5 rounded-full px-3 text-sm font-medium text-slate-600 transition-colors hover:bg-slate-100 hover:text-mira-ink"
        >
          <ArrowLeft size={16} /> Novo carrossel
        </Link>
        <SaveStatus state={save} onRetry={saver.flush} />
      </div>
      <h1 className="mt-1 text-2xl font-bold tracking-tight">{draft.title}</h1>

      <div className="mt-5 grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
        <div className={column}>
          <CarouselViewer
            label={draft.title}
            slides={draft.slides}
            style={draft.style}
            company={company}
            index={index}
            onIndexChange={setIndex}
            onSlideChange={changeSlide}
            thumbnails
          />
          <p className="mt-2 text-center text-xs text-mira-muted">Toque num texto da lâmina para editar.</p>
        </div>

        <div className={`${column} space-y-7 lg:max-w-none`}>
          {/* O trabalho principal no celular: levar as lâminas para a galeria e postar. Fica logo abaixo delas. */}
          <div className="flex flex-col items-center gap-1 sm:flex-row sm:flex-wrap sm:gap-x-2">
            <button
              type="button"
              onClick={() => openSave(draft.slides.map((_, i) => i))}
              className="btn-primary min-h-12 w-full px-6 text-[15px] sm:w-auto"
            >
              <Download size={17} aria-hidden="true" /> {total > 1 ? `Salvar as ${total} lâminas` : 'Salvar a lâmina'}
            </button>
            {total > 1 && (
              <button
                type="button"
                onClick={() => openSave([index])}
                className="inline-flex min-h-11 items-center rounded-full px-3 text-sm font-medium text-mira-blue transition-colors hover:bg-mira-blue/5"
              >
                Só a lâmina {index + 1}
              </button>
            )}
          </div>

          <Choices legend="Estilo" options={styles} value={draft.style} onChange={(style) => change({ style })} />

          <div>
            <div className="flex items-center justify-between gap-2">
              <label htmlFor={captionId} className="text-sm font-semibold">
                Legenda
              </label>
              <button
                type="button"
                onClick={() => void copy()}
                className="-mr-3 inline-flex min-h-11 items-center gap-1.5 rounded-full px-3 text-sm font-medium text-mira-blue transition-colors hover:bg-mira-blue/5"
              >
                {copied ? <Check size={16} /> : <Copy size={16} />}
                {copied ? 'Copiada!' : 'Copiar'}
              </button>
            </div>
            <textarea
              id={captionId}
              ref={captionBox}
              value={draft.caption}
              onChange={(e) => change({ caption: e.target.value })}
              maxLength={CAPTION_MAX}
              rows={7}
              className="mt-1 block w-full resize-y rounded-2xl bg-mira-bg px-4 py-3 text-[16px] leading-relaxed ring-1 ring-slate-200 focus:outline-none focus:ring-2 focus:ring-mira-blue"
            />
            <p className="mt-1 text-right text-xs tabular-nums text-mira-muted">
              {draft.caption.length}/{CAPTION_MAX}
            </p>
            <span role="status" className="sr-only">
              {copied ? 'Legenda copiada' : ''}
            </span>
          </div>
        </div>
      </div>

      <SaveSheet
        open={sheetOpen}
        onClose={() => setSheetOpen(false)}
        request={saving}
        title={draft.title}
        slides={draft.slides}
        style={draft.style}
        company={company}
        caption={draft.caption}
      />
    </div>
  )
}

const fade = {
  initial: { opacity: 0, y: 4 },
  animate: { opacity: 1, y: 0 },
  exit: { opacity: 0, transition: { duration: 0.15 } },
}

function SaveStatus({ state, onRetry }: { state: SaveState; onRetry: () => void }) {
  return (
    <div className="flex min-h-11 items-center text-sm" role="status">
      <AnimatePresence mode="wait" initial={false}>
        {state === 'saving' && (
          <motion.span key="saving" {...fade} className="flex items-center gap-1.5 text-mira-muted">
            <LoaderCircle size={15} className="animate-spin motion-reduce:animate-none" /> Salvando…
          </motion.span>
        )}
        {state === 'saved' && (
          <motion.span key="saved" {...fade} className="flex items-center gap-1.5 font-medium text-emerald-700">
            <Check size={16} /> Salvo
          </motion.span>
        )}
        {state === 'invalid' && (
          <motion.span key="invalid" {...fade} className="text-red-600">
            O título da lâmina não pode ficar vazio.
          </motion.span>
        )}
        {state === 'error' && (
          <motion.span key="error" {...fade} className="flex items-center gap-2 text-red-600">
            Não consegui salvar.
            <button type="button" onClick={onRetry} className="min-h-11 font-semibold underline">
              Tentar de novo
            </button>
          </motion.span>
        )}
      </AnimatePresence>
    </div>
  )
}
