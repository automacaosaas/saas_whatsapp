import { ArrowUp, Shuffle } from 'lucide-react'
import { BRAND } from '../../brand'
import { HANDOFF_MAX_CHARS } from '../../handoff'
import { SHADOW_FLOAT } from '../../mock/classes'
import { PillLink } from '../kit/parts'
import { CHAT_COPY, PLACEHOLDERS, SUGGESTIONS } from './copy'

/**
 * A caixa do "Por onde começamos?" como sai do servidor (docs/MIRA_SITE.md, seções 4.11 e 11), no formato da caixa do
 * app (branca, raio 28, sombra `float`) dentro da bandeja `paper` do Zaro. Funciona sem JavaScript: os botões são
 * links comuns para /criar-conta e /entrar, e o de enviar leva ao cadastro. Com o realce `chat`
 * (comecar/chatClient.ts), o texto vai junto, pelo `sessionStorage`.
 *
 * Nunca dê `name` à caixa: sem script, o navegador mandaria o texto na URL. O formulário não tem `action` nem `method`.
 */
export function ChatBox() {
  return (
    <form data-chat="" noValidate aria-label={CHAT_COPY.formLabel} className="mx-auto mt-10 w-full max-w-[640px] md:mt-12 xl:max-w-[720px]">
      <div className="rounded-[32px] bg-[#F2F1EC] p-2 ring-1 ring-[#CFCEC6]">
        <div
          className={`rounded-[28px] bg-white ${SHADOW_FLOAT} ring-1 ring-[#7A7970]/35 transition-shadow duration-200 focus-within:ring-2 focus-within:ring-[#1D4ED8]`}
        >
          <label htmlFor="comecar-pedido" className="sr-only">
            {CHAT_COPY.fieldLabel}
          </label>
          <textarea
            id="comecar-pedido"
            data-chat-input=""
            rows={3}
            maxLength={HANDOFF_MAX_CHARS}
            placeholder={PLACEHOLDERS[0]}
            aria-describedby="comecar-privacidade"
            className="block max-h-[200px] min-h-[76px] w-full resize-none bg-transparent px-5 pt-4 text-[16px] leading-relaxed text-[#0B1530] placeholder:text-[#5E5D56] focus:outline-none md:min-h-[96px]"
          />
          <div className="flex items-center justify-between gap-2 px-2.5 pb-2.5">
            <button
              type="button"
              data-chat-idea=""
              className={`inline-flex min-h-11 items-center gap-2 rounded-full px-3 text-[14px] font-medium text-[#26282E] transition-colors hover:bg-[#F2F1EC]`}
            >
              <Shuffle size={16} aria-hidden="true" />
              {CHAT_COPY.anotherIdea}
            </button>
            <div className="flex items-center gap-2">
              <span data-chat-count="" hidden className="font-mono text-[12px] tabular-nums text-[#5E5D56]" />
              <button
                type="submit"
                data-chat-send=""
                formAction={BRAND.links.signUp}
                aria-label={CHAT_COPY.sendLabel}
                className={`flex h-11 w-11 items-center justify-center rounded-full bg-[#0B1530] text-white transition-colors duration-200 hover:bg-[#1D4ED8]`}
              >
                <ArrowUp size={18} aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </div>
      <p data-chat-status="" role="status" className="mt-2 min-h-[1.25rem] text-center text-[14px] text-[#A8380F]" />

      <div role="group" aria-label={CHAT_COPY.suggestionsLabel} className="mt-2 flex flex-wrap justify-center gap-2 md:mx-auto md:max-w-[460px] xl:-mx-12 xl:max-w-none">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.label}
            type="button"
            data-chat-suggestion={s.text}
            className={`min-h-11 rounded-full bg-[#F2F1EC] px-4 text-[14px] font-medium text-[#26282E] ring-1 ring-inset ring-[#CFCEC6] transition-colors hover:bg-white hover:ring-[#7A7970]`}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div className="mt-8 flex flex-col items-stretch gap-2 sm:flex-row sm:items-center sm:justify-center sm:gap-3">
        <PillLink href={BRAND.links.signUp} variant="ink" size="lg" handoff="criar-conta">
          {CHAT_COPY.signUp}
        </PillLink>
        <PillLink href={BRAND.links.signIn} variant="paper" size="lg" handoff="entrar">
          {CHAT_COPY.signIn}
        </PillLink>
      </div>
      <p data-chat-carries="" hidden className="mt-3 text-center font-mono text-[12px] text-[#065F46]">
        {CHAT_COPY.carries}
      </p>
      <p id="comecar-privacidade" className="mx-auto mt-4 max-w-[52ch] text-center font-mono text-[13px] leading-[1.5] text-[#5E5D56]">
        {CHAT_COPY.privacy}
      </p>
    </form>
  )
}
