import { useStore } from '../../lib/store'
import { spanText } from '../../lib/voice'

/**
 * A seção "Voz" de Privacidade e segurança: o que acontece com um áudio, só com o que o código faz (o servidor não
 * guarda o áudio, pede ao transcritor para não usá-lo em melhoria de modelos e conta só os segundos usados no mês).
 */
export function VoicePrivacy() {
  const { me } = useStore()
  const voice = me?.voice

  if (!voice?.enabled) {
    return (
      <>
        <p className="text-sm leading-relaxed text-mira-muted">
          A voz ainda não está ligada, então eu não uso o microfone. Por enquanto, é só escrever pra mim.
        </p>
        <p className="mt-2 text-sm leading-relaxed text-slate-600">
          Com a voz ligada, eu transformo o áudio em texto e não guardo a gravação.
        </p>
      </>
    )
  }

  const destination = voice.provider
    ? `A gravação vai para a ${voice.provider}, o serviço que transforma a fala em texto.`
    : 'A gravação vai para o serviço que transforma a fala em texto.'
  return (
    <>
      <p className="text-sm leading-relaxed text-mira-muted">
        Quando você me manda um áudio, eu transformo a sua fala em texto para entender o pedido.
      </p>
      <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-slate-600 marker:text-mira-blue">
        <li>O microfone só fica ligado enquanto você grava, até {spanText(voice.maxSeconds)} por áudio.</li>
        <li>{destination} Eu peço para o seu áudio não ser usado para melhorar os modelos de lá.</li>
        <li>
          Eu não guardo o áudio: ele só existe enquanto vira texto. Fica o texto, na conversa, e quantos segundos de voz
          você usou no mês.
        </li>
        <li>Eu não reconheço ninguém pela voz e não uso seus áudios para treinar nada.</li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-mira-muted">
        Para tirar a permissão do microfone, use as configurações do navegador.
      </p>
    </>
  )
}
