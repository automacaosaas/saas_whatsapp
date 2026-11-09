import { useId } from 'react'
import type { ReactNode } from 'react'
import { Sheet } from './Sheet'

interface Props {
  open: boolean
  title: string
  children?: ReactNode
  confirmLabel: string
  busyLabel: string
  busy?: boolean
  /** Ação que não tem volta: o botão fica vermelho. */
  danger?: boolean
  onConfirm: () => void
  onClose: () => void
}

/** Pergunta antes de uma ação importante. Use dados que continuam lá depois de fechar, para a saída animada. */
export function Confirm({ open, title, children, confirmLabel, busyLabel, busy, danger, onConfirm, onClose }: Props) {
  const bodyId = useId()
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={title}
      role="alertdialog"
      describedBy={children ? bodyId : undefined}
      heading={<h2 className="text-lg font-semibold tracking-tight">{title}</h2>}
    >
      {children && (
        <div id={bodyId} className="mt-1 text-sm leading-relaxed text-mira-muted">
          {children}
        </div>
      )}
      <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <button type="button" onClick={onClose} className="btn-secondary min-h-11 px-5 text-sm">
          Cancelar
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={busy}
          className={`${danger ? 'btn-danger' : 'btn-primary'} min-h-11 px-5 text-sm`}
        >
          {busy ? busyLabel : confirmLabel}
        </button>
      </div>
    </Sheet>
  )
}
