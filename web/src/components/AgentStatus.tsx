import { timeAgo } from '../lib/time'
import { useNow } from '../lib/useNow'

interface Props {
  /** Avisos abertos: aparece um número (branco no noite) ao lado do selo. */
  count?: number
  /** Última verificação da empresa: mostra "verifiquei agora" / "verifiquei há 2 min". */
  lastCheck?: Date
  /**
   * Abre os avisos: com ela, a pílula vira um botão ("De olho, verifiquei agora, 2 avisos. Ver avisos"). Sem ela, é
   * só o selo.
   */
  onOpen?: () => void
  className?: string
}

/**
 * Selo "De olho": a Luvela está vigiando a empresa. O ponto verde pulsa com um anel que se expande (parado para quem
 * pede menos movimento). Com `onOpen`, um toque leva aos avisos, de qualquer tela.
 *
 * O nome do botão vem do próprio texto à vista, na mesma ordem (WCAG 2.5.3: quem fala "De olho" para o comando de voz
 * acha o botão). As vírgulas e o "Ver avisos" existem só para o leitor de tela; os espaços entre as partes ficam no
 * próprio botão, para nenhuma palavra grudar na outra ("De olho2").
 */
export function AgentStatus({ count = 0, lastCheck, onOpen, className = '' }: Props) {
  const now = useNow(Boolean(lastCheck))
  const pill = `inline-flex min-w-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-white/85 py-1 pl-2 pr-2.5 text-xs font-semibold text-mira-ink shadow-soft ring-1 ring-black/5 backdrop-blur ${className}`

  const content = (
    <>
      <span className="relative flex h-2 w-2 shrink-0" aria-hidden="true">
        <span className="absolute inset-0 animate-pulse-ring rounded-full bg-mira-green motion-reduce:animate-none" />
        <span className="relative h-2 w-2 rounded-full bg-mira-green" />
      </span>
      De olho
      {/* Em telas bem estreitas, a hora encolhe (com reticências) antes de empurrar a página para o lado. */}
      {lastCheck && (
        <>
          <span className="sr-only">,</span>{' '}
          <span className="truncate font-medium text-mira-muted">
            <span aria-hidden="true">·</span> verifiquei {timeAgo(lastCheck, now)}
          </span>
        </>
      )}
      {count > 0 && (
        <>
          <span className="sr-only">,</span>{' '}
          <span className="ml-0.5 shrink-0 rounded-full bg-mira-ink px-1.5 text-[11px] leading-[18px] text-white">
            {count} <span className="sr-only">{count === 1 ? 'aviso' : 'avisos'}</span>
          </span>
        </>
      )}
      {onOpen && (
        <>
          <span className="sr-only">{count > 0 ? '.' : ', nenhum aviso agora.'}</span> <span className="sr-only">Ver avisos</span>
        </>
      )}
    </>
  )

  if (!onOpen) return <span className={pill}>{content}</span>

  return (
    <button
      type="button"
      onClick={onOpen}
      // O ::before invisível leva a área de toque a 44 px de altura sem mudar o desenho da pílula.
      className={`${pill} relative transition-colors duration-200 ease-mira before:absolute before:inset-x-0 before:-inset-y-2.5 before:content-[''] hover:bg-white hover:ring-mira-ink/25`}
    >
      {content}
    </button>
  )
}
