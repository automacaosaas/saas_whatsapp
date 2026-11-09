import { useLayoutEffect, useRef, useState } from 'react'
import type { CSSProperties } from 'react'

interface Props {
  value: string
  /** Sem isso o texto é só para ver (e para exportar). */
  onChange?: (value: string) => void
  /** Ao sair da edição, com o texto final (ex.: apagar um item que ficou vazio). */
  onDone?: (value: string) => void
  /** Não pode ficar em branco: se sair vazio, volta o texto de antes. */
  required?: boolean
  maxLength: number
  /** Nome do campo em edição, para leitores de tela (ex.: "Título da lâmina 2"). */
  label: string
  /** Mostrado só na edição, quando o texto está vazio. */
  placeholder?: string
  as?: 'h2' | 'p' | 'span'
  className?: string
  style?: CSSProperties
}

/** Texto da lâmina que vira campo ao tocar, com a mesma tipografia: a edição acontece no lugar. */
export function EditableText({
  value,
  onChange,
  onDone,
  required,
  maxLength,
  label,
  placeholder,
  as: Tag = 'p',
  className = '',
  style,
}: Props) {
  const [editing, setEditing] = useState(false)
  const before = useRef(value)
  const area = useRef<HTMLTextAreaElement>(null)
  const display = useRef<HTMLElement | null>(null)
  // Quem terminou pelo teclado (Enter ou Esc) volta para o texto; quem tocou fora segue para onde tocou.
  const fromKeyboard = useRef(false)

  // O campo cresce com o texto, para a lâmina não mudar de cara durante a edição.
  useLayoutEffect(() => {
    const el = area.current
    if (!el) return
    el.style.height = '0px'
    el.style.height = `${el.scrollHeight}px`
  }, [editing, value, style?.fontSize])

  // De volta ao texto depois de terminar pelo teclado: o foco não cai no começo da página.
  useLayoutEffect(() => {
    if (editing || !fromKeyboard.current) return
    fromKeyboard.current = false
    display.current?.focus()
  }, [editing])

  if (!onChange) {
    return value ? (
      <Tag className={`whitespace-pre-line ${className}`} style={style}>
        {value}
      </Tag>
    ) : null
  }

  const start = () => {
    before.current = value
    setEditing(true)
  }

  if (editing) {
    return (
      <textarea
        ref={area}
        autoFocus
        rows={1}
        value={value}
        maxLength={maxLength}
        aria-label={label}
        onChange={(e) => onChange(e.target.value)}
        onBlur={() => {
          setEditing(false)
          if (required && !value.trim()) onChange(before.current)
          onDone?.(value)
        }}
        onKeyDown={(e) => {
          // Só o texto corrido tem várias linhas; no título e nos itens, Enter confirma. Esc confirma em qualquer campo.
          if (e.key === 'Escape' || (e.key === 'Enter' && Tag !== 'p')) {
            e.preventDefault()
            fromKeyboard.current = true
            e.currentTarget.blur()
          }
        }}
        // O contorno segue a cor do texto: branco nas lâminas escuras, azul-marinho na clara (sempre com contraste).
        className={`block w-full resize-none overflow-hidden rounded-[18px] bg-transparent outline-dashed outline-[6px] outline-offset-[12px] outline-current focus-visible:outline-current ${className}`}
        style={style}
      />
    )
  }

  return (
    <Tag
      ref={(el: HTMLElement | null) => {
        display.current = el
      }}
      role="button"
      tabIndex={0}
      title="Toque para editar"
      onClick={start}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          start()
        }
      }}
      className={`cursor-text whitespace-pre-line rounded-[18px] outline-offset-[12px] hover:outline-dashed hover:outline-[6px] focus-visible:outline-[8px] focus-visible:outline-current ${
        value ? '' : 'opacity-60'
      } ${className}`}
      style={style}
    >
      {value || placeholder}
    </Tag>
  )
}
