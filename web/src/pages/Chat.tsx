import { Trash2 } from 'lucide-react'
import { useIsPresent } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { ChatThread } from '../components/ChatThread'
import type { ChatThreadHandle } from '../components/ChatThread'
import { Confirm } from '../components/Confirm'
import { Alert } from '../components/ui'
import { ApiError } from '../lib/api'
import { NEW_CHAT_PATH } from '../lib/newChat'
import type { NewChatState } from '../lib/newChat'
import { useStore } from '../lib/store'
import type { Thread } from '../lib/types'
import { useMiraScreen } from '../lib/useMiraScreen'

const NEW = 'novo'
const NEW_PATH = NEW_CHAT_PATH

/**
 * A tela do Chat: a conversa com a Luvela (`ChatThread`) no endereço dela. Aqui fica só o caminho: /chat/novo abre a
 * conversa com o pedido que veio do Início ou de Rotinas e, quando ela fica pronta, troca o endereço pelo id real.
 */
export function Chat() {
  const { id = NEW } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  // Na troca de página, a tela que sai fica alguns instantes na tela (animação) e já vê o endereço novo: ela não age.
  const present = useIsPresent()
  const conversation = useRef<ChatThreadHandle>(null)
  const here = useRef(location)
  const mounted = useRef(false)
  const startedKey = useRef<string | null>(null)
  const startedHere = useRef(false)
  const created = useRef<string | null>(null)
  // Se a Luvela for chamada daqui (o painel), ela sabe qual conversa está aberta.
  useMiraScreen(id === NEW ? 'chat' : { screen: 'chat', entityType: 'thread', entityId: id })

  useEffect(() => {
    here.current = location
  })

  useEffect(() => {
    mounted.current = true
    return () => {
      mounted.current = false
    }
  }, [])

  const isNew = id === NEW
  const state = (location.state ?? null) as NewChatState | null
  const newText = state?.text
  const newStarted = Boolean(state?.started)
  // O pedido veio de um áudio do dono (a caixa do Início ou de Rotinas): a mensagem sai marcada "por voz".
  const newVia = state?.via

  // A conversa nova saiu: a entrada do histórico passa a dizer "já enviado" (recarregar a página não cria de novo).
  const markStarted = useCallback(
    (text: string) => {
      startedHere.current = true
      navigate(NEW_PATH, { replace: true, state: { text, started: true } satisfies NewChatState })
    },
    [navigate],
  )

  // Pronta: se a pessoa ainda estiver esperando aqui, troca a URL pelo id real.
  const openCreated = useCallback(
    (thread: Thread) => {
      created.current = thread.id
      if (mounted.current && here.current.pathname === NEW_PATH) navigate(`/chat/${thread.id}`, { replace: true })
    },
    [navigate],
  )

  useEffect(() => {
    if (!present || !isNew || location.pathname !== NEW_PATH) return
    if (newStarted) {
      // Voltou (pelo histórico) para uma conversa nova que já ficou pronta: abre ela.
      if (startedHere.current) {
        if (created.current) navigate(`/chat/${created.current}`, { replace: true })
        return
      }
      // A página recarregou (ou o app reabriu) depois do envio: a conversa já existe, então não manda de novo.
      navigate('/', { replace: true })
      return
    }
    if (!newText) {
      navigate('/', { replace: true })
      return
    }
    if (startedKey.current === location.key) return
    startedKey.current = location.key
    conversation.current?.start(newText, newVia === 'voice' ? { via: 'voice' } : undefined)
  }, [present, isNew, location.pathname, location.key, newText, newStarted, newVia, navigate])

  return (
    <ChatThread
      ref={conversation}
      threadId={isNew ? null : id}
      draftTitle={newText}
      onStart={markStarted}
      onCreated={openCreated}
      headerAction={isNew ? undefined : <DeleteConversation threadId={id} onDeleted={() => navigate('/', { replace: true })} />}
    />
  )
}

/** "Apagar conversa": as mensagens saem de vez. O que eu anotei no Cérebro e os lembretes continuam lá. */
function DeleteConversation({ threadId, onDeleted }: { threadId: string; onDeleted: () => void }) {
  const { deleteThread } = useStore()
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const remove = async () => {
    setBusy(true)
    setError('')
    try {
      await deleteThread(threadId)
      setOpen(false)
      onDeleted()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Algo deu errado. Tente de novo.')
    } finally {
      setBusy(false)
    }
  }
  return (
    <>
      <button
        type="button"
        onClick={() => {
          setError('')
          setOpen(true)
        }}
        aria-label="Apagar conversa"
        title="Apagar conversa"
        className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 transition-colors hover:bg-red-50 hover:text-red-700"
      >
        <Trash2 size={18} aria-hidden="true" />
      </button>
      <Confirm
        open={open}
        title="Apagar esta conversa?"
        confirmLabel="Apagar conversa"
        busyLabel="Apagando…"
        busy={busy}
        danger
        onConfirm={() => void remove()}
        onClose={() => setOpen(false)}
      >
        As mensagens saem de vez, as suas e as minhas. O que eu anotei no Cérebro e os lembretes continuam lá: para
        tirar, apague no Cérebro ou em Rotinas.
        {error && <Alert className="mt-3">{error}</Alert>}
      </Confirm>
    </>
  )
}
