import { BRAND } from '../../brand'
import { HANDOFF_MAX_CHARS } from '../../handoff'
import { Icon } from '../../ui/Icon'
import { MainCta } from '../../ui/MainCta'
import { Pill } from '../../ui/Pill'
import { CHAT_COPY, PLACEHOLDER, SUGGESTIONS } from './copy'

/**
 * A caixa do primeiro pedido (spec v2, 2.9), SÓ no build do app: a vitrine não desenha este componente (uma caixa que
 * não guarda nada não deveria existir), e o cliente dela (chatClient.ts) nem entra no pacote da vitrine.
 *
 * Funciona sem JavaScript: os botões da conta são links comuns e o de enviar leva ao cadastro. Com o realce `chat`, o
 * texto vai junto pelo `sessionStorage` desta aba (handoff.ts): nenhuma requisição, nenhuma chamada de IA.
 *
 * Nunca dê `name` à caixa: sem script, o navegador mandaria o texto na URL. O formulário não tem `action` nem `method`.
 */
export function ChatBox() {
  return (
    <form data-chat="" noValidate aria-label={CHAT_COPY.formLabel} className="mx-auto mt-8 w-full max-w-[640px]">
      <div className="rounded-[28px] bg-branco [box-shadow:inset_0_0_0_1px_rgba(11,21,48,.14),var(--borda-papel-1),var(--sombra-2)] focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-azul-texto">
        <label htmlFor="comecar-pedido" className="block px-5 pt-4 text-left text-[13px] font-semibold leading-none text-apagado">
          {CHAT_COPY.fieldLabel}
        </label>
        <textarea
          id="comecar-pedido"
          data-chat-input=""
          rows={2}
          maxLength={HANDOFF_MAX_CHARS}
          placeholder={PLACEHOLDER}
          aria-describedby="comecar-privacidade"
          className="block max-h-[200px] min-h-[64px] w-full resize-none bg-transparent px-5 pt-2 text-[16px] leading-relaxed text-noite placeholder:text-apagado focus:outline-none"
        />
        <div className="flex items-center justify-end gap-2 px-2.5 pb-2.5">
          <span data-chat-count="" hidden className="font-mono text-[12px] tabular-nums text-apagado" />
          <button
            type="submit"
            data-chat-send=""
            formAction={BRAND.links.signUp}
            aria-label={CHAT_COPY.sendLabel}
            className="grid h-11 w-11 place-items-center rounded-full bg-noite text-branco transition-colors duration-200 ease-ui fino:hover:bg-anil-noite"
          >
            <Icon name="arrow-up" size={18} strokeWidth={2} />
          </button>
        </div>
      </div>
      <p data-chat-status="" role="status" className="m-0 mt-2 min-h-[21px] text-center text-[14px] font-semibold leading-[1.5] text-noite" />

      <div role="group" aria-label={CHAT_COPY.suggestionsLabel} className="mt-1 flex flex-wrap justify-center gap-2">
        {SUGGESTIONS.map((suggestion) => (
          <Pill key={suggestion.label} as="button" tone="branco" data-chat-suggestion={suggestion.text} className="px-4 text-[14px] font-medium">
            {suggestion.label}
          </Pill>
        ))}
      </div>

      <MainCta place="comecar" mode="app" className="mt-8" />
      <p data-chat-carries="" className="invisible m-0 mt-2 text-center font-mono text-[12px] leading-[1.5] text-verde-texto">
        {CHAT_COPY.carries}
      </p>
      <p id="comecar-privacidade" className="m-0 mx-auto mt-3 max-w-[560px] text-center text-[14px] leading-[1.5] text-apagado">
        {CHAT_COPY.privacy}
      </p>
    </form>
  )
}
