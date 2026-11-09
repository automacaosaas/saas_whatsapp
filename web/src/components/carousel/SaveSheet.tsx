import { Check, CircleCheck, Copy, Download, LoaderCircle, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { fileSlug } from '../../lib/carousel'
import { canShareImages, saveFile, shareFiles } from '../../lib/download'
import type { CarouselStyle, Slide } from '../../lib/types'
import { Sheet } from '../Sheet'
import { Alert } from '../ui'
import { ExportUnavailable, renderSlides, zipFiles } from './exportSlides'
import { SlideCanvas } from './SlideCanvas'

/** O que salvar: as lâminas (todas, ou só a que está na tela) e um número novo a cada vez que a folha abre. */
export interface SaveRequest {
  indices: number[]
  job: number
}

interface Content {
  title: string
  slides: Slide[]
  style: CarouselStyle
  company: string
  caption: string
}

interface Props extends Content {
  open: boolean
  onClose: () => void
  /** Continua aqui depois de fechar, para a folha sair animada com o mesmo conteúdo. */
  request: SaveRequest | null
}

const UNAVAILABLE = 'Não consegui preparar as imagens agora. Confira sua internet ou atualize a página e tente de novo.'

const pngName = (base: string, i: number) => `${base}-${String(i + 1).padStart(2, '0')}.png`

/** Download comum: uma lâmina desce como PNG; várias, juntas num .zip. */
async function download(files: File[], base: string, signal?: AbortSignal) {
  const one = files.length === 1
  const blob = one ? files[0] : await zipFiles(files.map((file) => ({ name: file.name, blob: file })))
  signal?.throwIfAborted()
  saveFile(blob, one ? files[0].name : `${base}.zip`)
}

/**
 * Salvar as lâminas para postar. A folha prepara as imagens no tamanho do Instagram e então, no celular, entrega todas
 * ao menu de compartilhar do aparelho (de lá vão para as fotos); no computador, baixa num .zip sozinha. O menu do
 * celular abre num segundo toque: preparar 7 a 10 imagens passa do tempo que o navegador dá depois do primeiro.
 */
export function SaveSheet({ open, onClose, request, ...content }: Props) {
  const count = request?.indices.length ?? 0
  const heading =
    count > 1
      ? `Salvar as ${count} lâminas`
      : request && content.slides.length > 1
        ? `Salvar a lâmina ${request.indices[0] + 1}`
        : 'Salvar a lâmina'

  return (
    <Sheet open={open} onClose={onClose} title={heading} heading={<h2 className="text-lg font-semibold tracking-tight">{heading}</h2>}>
      {request && <SaveFlow key={request.job} open={open} indices={request.indices} {...content} />}
    </Sheet>
  )
}

type Step = 'preparing' | 'ready' | 'saved' | 'failed'

function SaveFlow({ open, indices, title, slides, style, company, caption }: Content & { open: boolean; indices: number[] }) {
  // Decidido ao abrir: menu de compartilhar no celular, download no computador.
  const [share] = useState(() => canShareImages())
  const [step, setStep] = useState<Step>('preparing')
  const [progress, setProgress] = useState(0)
  const [files, setFiles] = useState<File[]>([])
  const [problem, setProblem] = useState('')
  // O menu do celular falhou (não abriu): o download comum fica no lugar dele.
  const [shareFailed, setShareFailed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState<'yes' | 'no' | null>(null)
  const copyTimer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const nodes = useRef<(HTMLDivElement | null)[]>([])
  const base = fileSlug(title)
  const total = indices.length
  const many = total > 1
  const viaShare = share && !shareFailed

  useEffect(() => () => clearTimeout(copyTimer.current), [])

  // As lâminas em tamanho real entram na página (fora da vista) só enquanto viram imagem. Fechar a folha interrompe.
  useEffect(() => {
    if (!open || step !== 'preparing') return
    const controller = new AbortController()
    const { signal } = controller
    const prepare = async () => {
      try {
        const targets = indices.map((i) => nodes.current[i] as HTMLElement)
        const blobs = await renderSlides(targets, { signal, onProgress: setProgress })
        const made = blobs.map((blob, k) => new File([blob], pngName(base, indices[k]), { type: 'image/png' }))
        // No computador, o toque em "Salvar" já era o pedido: o download começa sozinho.
        if (!share) await download(made, base, signal)
        setFiles(made)
        setStep(share ? 'ready' : 'saved')
      } catch (err) {
        if (signal.aborted) return
        setProblem(err instanceof ExportUnavailable ? UNAVAILABLE : 'Não consegui gerar as imagens. Tente de novo.')
        setStep('failed')
      }
    }
    void prepare()
    return () => controller.abort()
  }, [open, step, indices, base, share])

  const retry = () => {
    setProblem('')
    setProgress(0)
    setStep('preparing')
  }

  // Direto do toque, sem esperar nada antes: o navegador só abre o menu assim.
  const saveToPhone = () => {
    if (busy) return
    setBusy(true)
    setProblem('')
    shareFiles(files)
      .then((saved) => {
        // Fechou o menu sem escolher: nada a dizer, a pessoa pode tocar de novo.
        if (saved) setStep('saved')
      })
      .catch(() => {
        setShareFailed(true)
        setProblem('Não consegui abrir o menu do celular. Dá para baixar as imagens por aqui.')
      })
      .finally(() => setBusy(false))
  }

  const downloadNow = () => {
    if (busy) return
    setBusy(true)
    setProblem('')
    download(files, base)
      .then(() => setStep('saved'))
      .catch((err) => setProblem(err instanceof ExportUnavailable ? UNAVAILABLE : 'Não consegui baixar as imagens. Tente de novo.'))
      .finally(() => setBusy(false))
  }

  const copy = async () => {
    clearTimeout(copyTimer.current)
    try {
      await navigator.clipboard.writeText(caption)
      setCopied('yes')
      copyTimer.current = setTimeout(() => setCopied(null), 2000)
    } catch {
      setCopied('no')
    }
  }

  const status = {
    preparing: many ? 'Preparando as imagens no tamanho certo do Instagram…' : 'Preparando a imagem no tamanho certo do Instagram…',
    ready: viaShare
      ? `${many ? 'Prontas' : 'Pronta'}! No menu do celular, escolha onde salvar.`
      : `${many ? 'Prontas' : 'Pronta'} para baixar.`,
    saved: viaShare
      ? `Pronto! Agora é só escolher ${many ? 'as fotos' : 'a foto'} no Instagram.`
      : many
        ? `Pronto! Baixei as ${total} lâminas num .zip.`
        : `Pronto! Baixei a lâmina ${indices[0] + 1}.`,
    failed: '',
  }[step]

  // Uma ação forte por vez: o "Copiar legenda" só fica escuro quando não há outro botão principal na folha.
  const fallbackReady = share && shareFailed && step === 'ready'
  const primaryShown = step === 'failed' || viaShare || fallbackReady
  const big = 'min-h-12 px-6 text-[15px]'

  return (
    <div className="pb-1">
      {status && (
        <p
          role="status"
          className={`flex min-h-11 items-start gap-2 pt-1 text-[15px] leading-snug ${step === 'saved' ? 'font-medium text-emerald-700' : 'text-mira-ink'}`}
        >
          {step === 'preparing' && (
            <LoaderCircle size={18} aria-hidden="true" className="mt-0.5 shrink-0 animate-spin text-mira-blue motion-reduce:animate-none" />
          )}
          {step === 'saved' && <CircleCheck size={18} aria-hidden="true" className="mt-0.5 shrink-0" />}
          <span>
            {status}
            {step === 'preparing' && many && (
              <span aria-hidden="true" className="ml-1.5 whitespace-nowrap text-sm tabular-nums text-mira-muted">
                {Math.min(progress + 1, total)} de {total}
              </span>
            )}
          </span>
        </p>
      )}
      {problem && <Alert className="mt-1">{problem}</Alert>}

      <div className="mt-4 flex flex-col gap-2">
        {step === 'failed' ? (
          <button type="button" onClick={retry} className={`btn-primary ${big}`}>
            <RotateCcw size={17} aria-hidden="true" /> Tentar de novo
          </button>
        ) : viaShare ? (
          <button type="button" onClick={saveToPhone} disabled={step === 'preparing' || busy} className={`btn-primary ${big}`}>
            <Download size={17} aria-hidden="true" /> Salvar no celular
          </button>
        ) : (
          fallbackReady && (
            <button type="button" onClick={downloadNow} disabled={busy} className={`btn-primary ${big}`}>
              <Download size={17} aria-hidden="true" /> {many ? 'Baixar num .zip' : 'Baixar a imagem'}
            </button>
          )
        )}
        {caption.trim() && (
          <button type="button" onClick={() => void copy()} className={`${primaryShown ? 'btn-secondary' : 'btn-primary'} ${big}`}>
            {copied === 'yes' ? <Check size={17} aria-hidden="true" /> : <Copy size={17} aria-hidden="true" />}
            {copied === 'yes' ? 'Legenda copiada!' : 'Copiar legenda'}
          </button>
        )}
      </div>
      {copied === 'no' && <p className="mt-2 text-sm text-mira-muted">Não consegui copiar agora. Copie direto do campo Legenda.</p>}
      {step === 'saved' && !viaShare && (
        <button
          type="button"
          onClick={downloadNow}
          disabled={busy}
          className="mt-1 inline-flex min-h-11 items-center rounded-full px-3 text-sm font-medium text-mira-blue transition-colors hover:bg-mira-blue/5"
        >
          Baixar de novo
        </button>
      )}
      <span role="status" className="sr-only">
        {copied === 'yes' ? 'Legenda copiada' : ''}
      </span>

      {step === 'preparing' &&
        createPortal(
          <div aria-hidden="true" className="pointer-events-none fixed left-[-20000px] top-0">
            {indices.map((i) => (
              <SlideCanvas
                key={i}
                ref={(el) => {
                  nodes.current[i] = el
                }}
                slide={slides[i]}
                index={i}
                total={slides.length}
                style={style}
                company={company}
              />
            ))}
          </div>,
          document.body,
        )}
    </div>
  )
}
