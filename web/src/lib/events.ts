import type { MiraContext } from './screens'

/*
 * Eventos pequenos do app: uma tela pede algo a uma parte que mora em outro lugar (o painel da Luvela, o envio de notas)
 * sem passar pela loja. Quem escuta recebe na hora, dentro do mesmo toque: abrir o seletor de arquivos a partir de um
 * botão continua valendo como gesto da pessoa no navegador.
 */

type Listener<Args extends unknown[]> = (...args: Args) => void

function channel<Args extends unknown[]>() {
  // Cada inscrição é uma entrada própria: a mesma função inscrita duas vezes precisa sair duas vezes.
  const listeners = new Set<{ listener: Listener<Args> }>()
  return {
    emit(...args: Args): boolean {
      const now = [...listeners]
      let failure: { error: unknown } | undefined
      for (const entry of now) {
        // Quem saiu no meio (um ouvinte anterior desligou outro) não é chamado; quem entrou no meio espera o próximo.
        if (!listeners.has(entry)) continue
        try {
          entry.listener(...args)
        } catch (error) {
          failure ??= { error }
        }
      }
      // Um ouvinte com defeito não cala os outros; o erro dele aparece depois que todos ouviram.
      if (failure) throw failure.error
      return now.length > 0
    },
    on(listener: Listener<Args>): () => void {
      const entry = { listener }
      listeners.add(entry)
      return () => {
        listeners.delete(entry)
      }
    },
  }
}

const mira = channel<[context: MiraContext | undefined]>()
const documentUpload = channel<[]>()

/**
 * Abre a Luvela (o painel que flutua sobre as telas) com o contexto de onde o dono está; sem ele, o painel usa a tela
 * aberta. Devolve `false` quando ninguém atendeu (o painel não está montado): aí quem chamou pode levar ao Chat.
 */
export function openMira(context?: MiraContext): boolean {
  return mira.emit(context)
}

/** Quem abre a Luvela escuta aqui. Devolve a função que para de escutar (cabe no retorno de um `useEffect`). */
export function onOpenMira(listener: (context?: MiraContext) => void): () => void {
  return mira.on(listener)
}

/** Pede o envio de uma nota ou recibo, o mesmo do "+" da caixa. Devolve `false` quando ninguém atendeu. */
export function openDocumentUpload(): boolean {
  return documentUpload.emit()
}

/** Quem cuida do envio de notas escuta aqui. Devolve a função que para de escutar. */
export function onOpenDocumentUpload(listener: () => void): () => void {
  return documentUpload.on(listener)
}
