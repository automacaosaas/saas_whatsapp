import { Mic } from 'lucide-react'
import { useRef } from 'react'
import { correctInComposer } from '../lib/voice'

/** Até onde o leitor de tela lê a mensagem no nome do "Corrigir" (para cada botão dizer de qual áudio é). */
const LABEL_PREVIEW = 40

/**
 * A marca de uma mensagem do dono que veio de um áudio: "por voz" e "Corrigir" (o texto volta para a caixa da mesma
 * conversa, para o dono arrumar o que eu entendi errado e mandar de novo). Vai dentro do balão da mensagem.
 */
export function VoiceMark({ text }: { text: string }) {
  const root = useRef<HTMLSpanElement>(null)
  const preview = text.length > LABEL_PREVIEW ? `${text.slice(0, LABEL_PREVIEW).trimEnd()}…` : text
  return (
    <span ref={root} className="-mb-2 mt-1 flex items-center justify-end gap-1 whitespace-normal text-xs text-mira-muted">
      <Mic size={12} aria-hidden="true" />
      <span>por voz</span>
      <span aria-hidden="true">·</span>
      <button
        type="button"
        onClick={() => correctInComposer(text, root.current)}
        aria-label={`Corrigir: ${preview}`}
        className="-my-2 inline-flex min-h-11 items-center rounded-full px-1.5 font-semibold text-blue-700 hover:underline"
      >
        Corrigir
      </button>
    </span>
  )
}
