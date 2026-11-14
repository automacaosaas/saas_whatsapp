import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { AGENDA, NOTA, PIX } from '../data/cenario'
import { ICON_NAMES, Icon } from './Icon'
import { CTA_COPY, MainCta } from './MainCta'
import { Phone } from './Phone'
import { PhysicalCard } from './PhysicalCard'
import { Pill } from './Pill'
import { SCENE_TAG, SceneTag } from './SceneTag'
import { SectionHeader } from './SectionHeader'
import { SiteLogo } from './SiteLogo'
import { TwoTone } from './TwoTone'
import { LOCKUP, LOCKUP_SMALL, SYMBOL, SYMBOL_SMALL, WORDMARK, parseBrandSvg } from './brandSvg'
import { KitSheet } from './kit/KitSheet'
import { AgendaPage, ApprovalCard, Bubble, GENERIC_QR_PATH, GenericQr, NotaFiscal, NoticeCard, PixCard, QR_MODULES, Receipt, qrMatrix, qrPath } from './objects'
import { OBJECT_SIZES, PHONE_SIZES, cx } from './tokens'

const html = (node: React.ReactElement) => renderToStaticMarkup(node)
const dom = (node: React.ReactElement) => {
  const host = document.createElement('div')
  host.innerHTML = html(node)
  return host
}

describe('SiteLogo: sempre o arquivo desenhado, em uma cor', () => {
  it('os caminhos vêm de brand/logo e nenhum texto é digitado', () => {
    const logo = dom(<SiteLogo variant="lockup-small" tone="noite" height={22} label="Luvela, início" />).querySelector('svg') as SVGElement
    expect(logo.getAttribute('role')).toBe('img')
    expect(logo.getAttribute('aria-label')).toBe('Luvela, início')
    expect(logo.getAttribute('fill')).toBe('#0B1530')
    expect(logo.getAttribute('viewBox')).toBe('0 0 681.5 144.6')
    expect(logo.getAttribute('height')).toBe('22')
    expect(Number(logo.getAttribute('width'))).toBeCloseTo((22 * 681.5) / 144.6, 1)
    expect(Array.from(logo.querySelectorAll('path'), (p) => p.getAttribute('d'))).toEqual([...LOCKUP_SMALL.paths])
    expect(logo.querySelector('text')).toBeNull()
    expect(logo.textContent).toBe('')
    // Uma cor só: nenhum caminho traz cor própria (nada de urucum no logo do site).
    expect(logo.innerHTML).not.toMatch(/fill=|#D9481C/i)
  })

  it('sem label é decoração; luar na noite', () => {
    const logo = dom(<SiteLogo variant="symbol-small" tone="luar" height={16} />).querySelector('svg') as SVGElement
    expect(logo.getAttribute('aria-hidden')).toBe('true')
    expect(logo.hasAttribute('role')).toBe(false)
    expect(logo.getAttribute('fill')).toBe('#F6EDD8')
  })

  it('os cinco cortes são lidos dos SVG da marca', () => {
    expect(LOCKUP.paths).toHaveLength(3)
    expect(SYMBOL.box).toEqual([100, 86.72])
    expect(SYMBOL.paths[0]).toMatch(/^M84\.83 0\.85A50 50/)
    expect(SYMBOL_SMALL.paths).toHaveLength(2)
    expect(WORDMARK.paths).toHaveLength(1)
    expect(() => parseBrandSvg('<svg></svg>')).toThrow()
  })
})

describe('TwoTone e SectionHeader', () => {
  it('duas frases, dois tons, uma por linha', () => {
    const h1 = dom(<TwoTone as="h1" id="inicio-titulo" first="Sua empresa em órbita." second="A Luvela no centro." tone="noite" size="h1" align="center" />).firstElementChild as HTMLElement
    expect(h1.tagName).toBe('H1')
    expect(h1.id).toBe('inicio-titulo')
    expect(h1.className).toContain('t-h1')
    expect(h1.className).toContain('tt--noite')
    expect(Array.from(h1.children, (c) => [c.className, c.textContent])).toEqual([
      ['tt-1', 'Sua empresa em órbita.'],
      ['tt-2', 'A Luvela no centro.'],
    ])
    expect(h1.textContent).toBe('Sua empresa em órbita. A Luvela no centro.')
  })

  it('o cabeçalho: rótulo que se resolve, h2 com o id da seção e subtítulo', () => {
    const head = dom(<SectionHeader id="planos" label="Planos" title={['Comece grátis.', 'Cresça quando quiser.']} sub="Preços por mês." align="center" />)
    const header = head.querySelector('header') as HTMLElement
    expect(header.hasAttribute('data-reveal')).toBe(true)
    expect(header.className).toContain('lv-head--center')
    expect(head.querySelector('[data-decode]')?.textContent).toBe('Planos')
    expect(head.querySelector('h2')?.id).toBe('planos-titulo')
    expect(head.querySelector('h2')?.textContent).toBe('Comece grátis. Cresça quando quiser.')
    expect(head.querySelector('.lv-head__sub')?.textContent).toBe('Preços por mês.')
    const bare = dom(<SectionHeader id="acao" title={['A Luvela em ação.']} tone="noite" />)
    expect(bare.querySelector('[data-decode]')).toBeNull()
    expect(bare.querySelector('.tt-2')).toBeNull()
    expect(bare.querySelector('header')?.className).toContain('lv-head--noite')
  })
})

describe('Pill', () => {
  it('span por padrão; link com href; botão com aria-pressed', () => {
    expect(html(<Pill tone="branco">Agenda</Pill>)).toBe('<span class="lv-pill lv-pill--branco">Agenda</span>')
    const link = dom(
      <Pill as="a" tone="noite" size="lg" href="#acao">
        Ver
      </Pill>,
    ).firstElementChild as HTMLElement
    expect(link.tagName).toBe('A')
    expect(link.getAttribute('href')).toBe('#acao')
    expect(link.className).toBe('lv-pill lv-pill--noite lv-pill--lg')
    const button = dom(
      <Pill as="button" tone="branco" pressed data-scene-pick="pix">
        Cobrança no Pix
      </Pill>,
    ).firstElementChild as HTMLElement
    expect(button.tagName).toBe('BUTTON')
    expect(button.getAttribute('type')).toBe('button')
    expect(button.getAttribute('aria-pressed')).toBe('true')
    expect(button.getAttribute('data-scene-pick')).toBe('pix')
  })

  it('o adesivo: ícone genérico num círculo e o giro', () => {
    const pill = dom(
      <Pill tone="branco" icon="qr-code" rotate={-4}>
        Pix
      </Pill>,
    ).firstElementChild as HTMLElement
    expect(pill.className).toContain('lv-pill--icon')
    expect(pill.className).toContain('lv-rot')
    expect(pill.style.getPropertyValue('--rot')).toBe('-4deg')
    expect(pill.querySelector('.lv-pill__ic svg')?.getAttribute('aria-hidden')).toBe('true')
    expect(pill.textContent).toBe('Pix')
  })

  it('o estado nunca é um controle, nem quando pedem link', () => {
    const state = dom(
      <Pill as="a" tone="estado" href="/criar-conta">
        Abre em breve
      </Pill>,
    ).firstElementChild as HTMLElement
    expect(state.tagName).toBe('SPAN')
    expect(state.hasAttribute('href')).toBe(false)
    expect(state.hasAttribute('tabindex')).toBe(false)
  })
})

describe('PhysicalCard', () => {
  it('material, espessura, elevação, raio, brilho, giro e profundidade viram classes', () => {
    const card = dom(
      <PhysicalCard as="article" material="noite" thickness={2} elevation={3} radius="lg" sheen rotate={3} depth="mid" className="extra">
        x
      </PhysicalCard>,
    ).firstElementChild as HTMLElement
    expect(card.tagName).toBe('ARTICLE')
    expect(card.className).toBe('lv-card lv-card--noite lv-card--lg lv-card--t2 lv-card--e3 lv-card--mid lv-sheen lv-rot extra')
    expect(card.style.getPropertyValue('--rot')).toBe('3deg')
    expect(html(<PhysicalCard material="branco" thickness={0} />)).toBe('<div class="lv-card lv-card--branco lv-card--md"></div>')
    expect(html(<PhysicalCard material="papel" depth="back" />)).toContain('lv-card--back')
  })
})

describe('Phone', () => {
  it('um grupo com nome, a tela de quem usa e as peças de decoração escondidas', () => {
    const phone = dom(
      <Phone size="sm" finish="grafite" time="10:02" label="Celular da Marina: conversa com o Studio Bela" screen="conversa">
        <p id="conteudo-da-tela">oi</p>
      </Phone>,
    ).firstElementChild as HTMLElement
    expect(phone.getAttribute('role')).toBe('group')
    expect(phone.getAttribute('aria-label')).toBe('Celular da Marina: conversa com o Studio Bela')
    expect(phone.className).toBe('lv-phone lv-phone--sm lv-phone--grafite')
    expect(phone.querySelector('.lv-phone__screen--conversa .lv-phone__body #conteudo-da-tela')).not.toBeNull()
    expect(phone.querySelector('.lv-phone__status')?.getAttribute('aria-hidden')).toBe('true')
    expect(phone.querySelector('.lv-phone__status')?.textContent).toBe('10:02')
    expect(phone.querySelectorAll('.lv-phone__key')).toHaveLength(4)
    expect(phone.querySelectorAll('.lv-phone__edge')).toHaveLength(2)
    for (const part of ['ground', 'edge', 'key', 'island', 'glare']) {
      expect(phone.querySelector(`.lv-phone__${part}`)?.getAttribute('aria-hidden'), part).toBe('true')
    }
  })

  it('os dois tamanhos: 300 × 620 e 262 × 540, com a tela 28 px menor', () => {
    expect(PHONE_SIZES.lg).toMatchObject({ width: 300, height: 620, screen: { width: 272, height: 592 } })
    expect(PHONE_SIZES.sm).toMatchObject({ width: 262, height: 540, screen: { width: 234, height: 512 } })
  })
})

describe('MainCta: o único lugar que sabe o estado do lançamento', () => {
  it('app: o botão leva a /criar-conta com data-handoff; na navegação entra também "Entrar"', () => {
    const hero = dom(<MainCta place="hero" mode="app" />)
    const link = hero.querySelector('a') as HTMLAnchorElement
    expect(hero.querySelectorAll('a')).toHaveLength(1)
    expect(link.getAttribute('href')).toBe('/criar-conta')
    expect(link.getAttribute('data-handoff')).toBe('criar-conta')
    expect(link.textContent).toBe('Criar conta grátis')
    expect(link.className).toContain('lv-pill--luar')
    expect(link.className).toContain('lv-glint')
    expect(hero.textContent).not.toContain('Abre em breve')

    const nav = dom(<MainCta place="nav" mode="app" />)
    expect(Array.from(nav.querySelectorAll('a'), (a) => a.getAttribute('href'))).toEqual(['/entrar', '/criar-conta'])
    expect(nav.querySelector('.nav__longo')?.textContent).toBe('Criar conta grátis')
    expect(nav.querySelector('.nav__curto')?.textContent).toBe('Criar conta')

    expect(dom(<MainCta place="planos" mode="app" />).querySelector('a')?.className).toContain('lv-pill--noite')
    expect(Array.from(dom(<MainCta place="comecar" mode="app" />).querySelectorAll('a'), (a) => a.textContent)).toEqual(['Criar conta grátis', 'Entrar'])
  })

  it('vitrine: o estado (que não é link nem botão) + "Ver a Luvela em ação"; nada na navegação e nos planos', () => {
    for (const place of ['hero', 'comecar'] as const) {
      const cta = dom(<MainCta place={place} mode="vitrine" />)
      const status = cta.querySelector('[data-status]') as HTMLElement
      expect(status.tagName).toBe('SPAN')
      expect(status.textContent).toBe(CTA_COPY.status)
      expect(status.closest('a, button')).toBeNull()
      expect(cta.querySelectorAll('button')).toHaveLength(0)
      const links = Array.from(cta.querySelectorAll('a'))
      expect(links.map((a) => [a.getAttribute('href'), a.textContent])).toEqual([['#acao', 'Ver a Luvela em ação']])
      expect(cta.innerHTML).not.toMatch(/\/entrar|\/criar-conta|data-handoff/)
    }
    expect(html(<MainCta place="nav" mode="vitrine" />)).toBe('')
    expect(html(<MainCta place="planos" mode="vitrine" />)).toBe('')
  })

  it('sem `mode`, vale o modo do build', () => {
    expect(html(<MainCta place="hero" />)).toBe(html(<MainCta place="hero" mode="app" />))
  })
})

describe('SceneTag e Icon', () => {
  it('a etiqueta diz "A Luvela em ação" e se resolve uma vez', () => {
    const tag = dom(<SceneTag />)
    expect(tag.textContent).toBe(SCENE_TAG)
    expect(SCENE_TAG).toBe('A Luvela em ação')
    expect(tag.querySelector('[data-decode]')?.textContent).toBe(SCENE_TAG)
  })

  it('todo ícone é de traço, do tamanho pedido e decoração', () => {
    for (const name of ICON_NAMES) {
      const svg = dom(<Icon name={name} size={20} />).querySelector('svg') as SVGElement
      expect(svg.getAttribute('aria-hidden'), name).toBe('true')
      expect(svg.getAttribute('width')).toBe('20')
      expect(svg.getAttribute('fill')).toBe('none')
    }
    expect(ICON_NAMES).toEqual(expect.arrayContaining(['message-circle', 'calendar-days', 'qr-code', 'file-text', 'receipt-text', 'bell-ring', 'eye', 'mic', 'globe', 'map-pin', 'camera', 'store', 'brain', 'bot', 'check']))
  })

  it('cx junta só o que vale', () => {
    expect(cx('a', false, null, undefined, '', 'b')).toBe('a b')
  })
})

describe('objetos físicos', () => {
  it('são decoração por padrão; `decorative={false}` os mostra ao leitor de tela', () => {
    const nodes = [
      <ApprovalCard key="a" question="Marcar este lembrete?" accept="Marcar" />,
      <Receipt key="r" text="Lembrete marcado" />,
      <NoticeCard key="n" title="Ligar para o fornecedor" body="Você me pediu para lembrar hoje às 9h." />,
      <Bubble key="b" from="outro">
        Vocês abrem sábado?
      </Bubble>,
      <PixCard key="p" payee="Doce Maria" amount="R$ 180,00" />,
      <NotaFiscal key="nf" face="papel" />,
      <AgendaPage key="ag" weekday="sex." day="14" rows={AGENDA.linhas} />,
    ]
    for (const node of nodes) expect((dom(node).firstElementChild as HTMLElement).getAttribute('aria-hidden')).toBe('true')
    expect((dom(<Receipt text="ok" decorative={false} />).firstElementChild as HTMLElement).hasAttribute('aria-hidden')).toBe(false)
    expect((dom(<Bubble from="eu" decorative={false}>oi</Bubble>).firstElementChild as HTMLElement).hasAttribute('aria-hidden')).toBe(false)
  })

  it('o cartão de aprovação: pergunta, detalhe e dois botões desenhados (spans)', () => {
    const card = dom(<ApprovalCard question="Marcar este lembrete?" detail="Ligar para o fornecedor · sex., 9h" accept="Marcar" mark />)
    expect(card.querySelector('.lv-approval__q')?.textContent).toBe('Marcar este lembrete?')
    expect(card.querySelector('.lv-approval__d')?.textContent).toBe('Ligar para o fornecedor · sex., 9h')
    expect(Array.from(card.querySelectorAll('.lv-btn'), (b) => [b.tagName, b.textContent])).toEqual([
      ['SPAN', 'Marcar'],
      ['SPAN', 'Agora não'],
    ])
    expect(card.querySelectorAll('button, a')).toHaveLength(0)
    expect(card.querySelector('.lv-approval__mark svg')?.getAttribute('data-logo')).toBe('symbol-small')
    expect(dom(<ApprovalCard question="x" accept="Enviar" size="sm" />).firstElementChild?.className).toContain('lv-approval--sm')
  })

  it('interativo (só a ilha): dois botões de verdade, com nome que diz o que fazem ali', () => {
    const onAccept = vi.fn()
    const onDecline = vi.fn()
    const card = dom(
      <ApprovalCard
        question="Marcar este horário?"
        accept="Marcar"
        interactive={{ onAccept, onDecline, acceptName: 'Marcar (confirmar na cena)', declineName: 'Agora não (recusar na cena)' }}
      />,
    )
    expect((card.firstElementChild as HTMLElement).hasAttribute('aria-hidden')).toBe(false)
    const [accept, decline] = Array.from(card.querySelectorAll('button'))
    expect(accept.getAttribute('aria-label')).toBe('Marcar (confirmar na cena)')
    expect(accept.textContent).toBe('Marcar')
    expect(accept.hasAttribute('data-acao-confirm')).toBe(true)
    expect(decline.getAttribute('aria-label')).toBe('Agora não (recusar na cena)')
    expect(decline.hasAttribute('data-acao-decline')).toBe(true)
  })

  it('o recibo: o check é um ícone (nunca o caractere), com "Desfazer" quando pedem', () => {
    const receipt = dom(<Receipt text="Horário marcado: Marina, sex., 14h" undo />)
    expect(receipt.textContent).toBe('Horário marcado: Marina, sex., 14hDesfazer')
    expect(receipt.textContent).not.toContain('✓')
    expect(receipt.querySelector('svg.lv-receipt__ic')).not.toBeNull()
    expect(dom(<Receipt text="Pix recebido" tone="recebido" />).firstElementChild?.className).toContain('lv-receipt--recebido')
    expect(dom(<Receipt text="5 lembretes enviados" />).querySelector('.lv-receipt__undo')).toBeNull()
  })

  it('o aviso: o sino num azulejo e [Feito] [Adiar]', () => {
    const notice = dom(<NoticeCard title="Ligar para o fornecedor" body="Você me pediu para lembrar hoje às 9h." />)
    expect(notice.querySelector('.lv-icon-tile svg')).not.toBeNull()
    expect(Array.from(notice.querySelectorAll('.lv-btn'), (b) => b.textContent)).toEqual(['Feito', 'Adiar'])
  })

  it('o balão: de quem é, a etiqueta e a hora', () => {
    const bubble = dom(
      <Bubble from="eu" tag="Luvela · IA" time="10:02">
        Abrimos, das 9h às 13h.
      </Bubble>,
    ).firstElementChild as HTMLElement
    expect(bubble.className).toBe('lv-bubble lv-bubble--eu')
    expect(bubble.getAttribute('data-from')).toBe('eu')
    expect(bubble.querySelector('.lv-bubble__tag')?.textContent).toBe('Luvela · IA')
    expect(bubble.querySelector('.lv-bubble__time')?.textContent).toBe('10:02')
  })

  it('o cartão do Pix não é um cartão de banco: sem número, sem chip; o nome "Pix" é escrito', () => {
    const full = dom(<PixCard payee={PIX.recebedor} amount={PIX.valor} />)
    expect(full.textContent).toBe('PixcobrançaDoce MariaR$ 180,00')
    expect(full.querySelector('[data-qr="generico"]')).not.toBeNull()
    expect(full.innerHTML).not.toMatch(/\d{4}\s?\d{4}|chip|valid|cvv/i)
    const compact = dom(<PixCard payee={PIX.recebedor} amount={PIX.valor} size="compact" />)
    expect(compact.textContent).toBe('Doce Maria · PixR$ 180,00Copiar código')
    expect(compact.querySelectorAll('button, a')).toHaveLength(0)
    // O cartão de trás do herói não tem texto nenhum.
    expect(dom(<PixCard payee="x" amount="y" size="mini" />).textContent).toBe('')
  })

  it('a nota fiscal: o papel, a face lida e as miniaturas sem texto', () => {
    const paper = dom(<NotaFiscal face="papel" />)
    expect(Array.from(paper.querySelectorAll('.lv-nota__paper > span'), (s) => s.textContent).filter(Boolean)).toEqual([
      NOTA.numero,
      'Hortifruti',
      'Bom Dia',
      NOTA.entrega,
      `Total${NOTA.valor}`,
    ])
    const read = dom(<NotaFiscal face="lida" />)
    expect(Array.from(read.querySelectorAll('.lv-nota__v'), (s) => s.textContent)).toEqual(['Hortifruti Bom Dia', 'R$ 486,90', '20 nov'])
    expect(read.querySelector('.lv-nota__ok')?.textContent).toBe('Lida')
    expect(dom(<NotaFiscal face="papel" size="mini" />).textContent).toBe('')
    expect(dom(<NotaFiscal face="papel" size="thumb" />).textContent).toBe('')
    expect((dom(<NotaFiscal face="papel" rotate={-2} />).firstElementChild as HTMLElement).style.getPropertyValue('--rot')).toBe('-2deg')
  })

  it('a agenda: a faixa, o número e as linhas; a mini tem uma linha só', () => {
    const page = dom(<AgendaPage weekday={AGENDA.diaDaSemana} day={AGENDA.dia} rows={AGENDA.linhas} />)
    expect(page.querySelector('.lv-agenda__band')?.textContent).toBe('sex.')
    expect(page.querySelector('.lv-agenda__day')?.textContent).toBe('13')
    expect(Array.from(page.querySelectorAll('.lv-agenda__row'), (r) => [r.className.replace('lv-agenda__row', '').trim(), r.textContent])).toEqual([
      ['', '9h·Carlos'],
      ['lv-agenda__row--marcado', '14h·Marina'],
      ['lv-agenda__row--livre', '16h30·livre'],
    ])
    expect(dom(<AgendaPage weekday="sex." day="14" rows={AGENDA.linhas} size="mini" />).querySelectorAll('.lv-agenda__row')).toHaveLength(1)
    expect(OBJECT_SIZES.agenda.full).toEqual([150, 172])
  })
})

describe('GenericQr: parece um QR, não codifica nada', () => {
  const matrix = qrMatrix()

  it('21 × 21, com os três quadrados de canto e a margem clara em volta deles', () => {
    expect(matrix).toHaveLength(QR_MODULES)
    expect(matrix.every((row) => row.length === QR_MODULES)).toBe(true)
    const finder = (ox: number, oy: number) => {
      for (let y = 0; y < 7; y++) {
        for (let x = 0; x < 7; x++) {
          const ring = x === 0 || x === 6 || y === 0 || y === 6
          const core = x >= 2 && x <= 4 && y >= 2 && y <= 4
          expect(matrix[oy + y][ox + x]).toBe(ring || core)
        }
      }
    }
    finder(0, 0)
    finder(14, 0)
    finder(0, 14)
    // A margem (o oitavo módulo) é clara.
    for (let i = 0; i < 8; i++) {
      expect(matrix[7][i]).toBe(false)
      expect(matrix[i][7]).toBe(false)
      expect(matrix[7][13 + i]).toBe(false)
      expect(matrix[13][i]).toBe(false)
    }
  })

  it('não tem as linhas de sincronismo de um QR de verdade (nenhum leitor lê)', () => {
    // Num QR real, a linha 6 e a coluna 6 alternam escuro e claro entre os cantos. Aqui são sorteio.
    const timingRow = Array.from({ length: 5 }, (_, i) => matrix[6][8 + i])
    const timingCol = Array.from({ length: 5 }, (_, i) => matrix[8 + i][6])
    const alternates = (cells: boolean[]) => cells.every((cell, i) => cell === (i % 2 === 0))
    expect(alternates(timingRow) && alternates(timingCol)).toBe(false)
    // E o módulo escuro fixo de todo QR (coluna 8, linha 13) fica claro aqui.
    expect(matrix[13][8]).toBe(false)
  })

  it('o mesmo desenho sempre (a semente é fixa) e outro com outra semente', () => {
    expect(qrPath(qrMatrix())).toBe(GENERIC_QR_PATH)
    expect(qrPath(qrMatrix(1))).not.toBe(GENERIC_QR_PATH)
    expect(GENERIC_QR_PATH.startsWith('M0 0h7v1h-7z')).toBe(true)
    expect(GENERIC_QR_PATH).toMatchSnapshot()
  })

  it('um caminho só, na cor pedida, sempre decoração', () => {
    const svg = dom(<GenericQr size={56} tone="luar" />).querySelector('svg') as SVGElement
    expect(svg.querySelectorAll('path')).toHaveLength(1)
    expect(svg.getAttribute('fill')).toBe('#F6EDD8')
    expect(svg.getAttribute('aria-hidden')).toBe('true')
    expect(svg.getAttribute('viewBox')).toBe('0 0 21 21')
    expect(dom(<GenericQr size={56} tone="noite" />).querySelector('svg')?.getAttribute('fill')).toBe('#0B1530')
  })
})

describe('a folha do kit', () => {
  const sheet = dom(<KitSheet />)

  it('mostra cada objeto no papel e na noite', () => {
    for (const tone of ['papel', 'noite']) {
      const band = sheet.querySelector(`[data-kit-band="${tone}"]`) as HTMLElement
      for (const object of ['aprovacao', 'aviso', 'recibo', 'balao', 'pix', 'nota', 'agenda']) {
        expect(band.querySelector(`[data-object="${object}"]`), `${object} em ${tone}`).not.toBeNull()
      }
      expect(band.querySelectorAll('.lv-pill').length).toBeGreaterThan(8)
      expect(band.querySelector('[data-logo="lockup"]')).not.toBeNull()
    }
    expect(sheet.querySelector('[data-kit-band="noite"]')?.getAttribute('data-surface')).toBe('noite')
    expect(sheet.querySelectorAll('.lv-phone')).toHaveLength(4)
    // A bandeja (azulejo) saiu do kit em 13/11: a vitrine de "Tudo o que ela faz" põe os objetos direto no papel.
    expect(sheet.querySelector('.lv-tile')).toBeNull()
  })

  it('nenhuma cor quente: o kit não acende luz nenhuma', () => {
    expect(sheet.innerHTML).not.toMatch(/#D9481C|#F5A23A|urucum|chama/i)
    expect(sheet.querySelector('[data-light]')).toBeNull()
  })
})
