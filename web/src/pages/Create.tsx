import { ArrowRight, CircleCheck, Sparkles } from 'lucide-react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { CarouselEditor } from '../components/carousel/CarouselEditor'
import { CarouselForm } from '../components/carousel/CarouselForm'
import { CarouselList } from '../components/carousel/CarouselList'
import { CarouselSkeleton } from '../components/carousel/CarouselSkeleton'
import { CarouselViewer } from '../components/carousel/CarouselViewer'
import { Choices } from '../components/carousel/Controls'
import { CarouselSaver } from '../components/carousel/saver'
import { Confirm } from '../components/Confirm'
import { Alert, ErrorAlert, PageHeader } from '../components/ui'
import { STUDIO_PRICE } from '../config'
import { aiLabel } from '../lib/ai'
import { api, ApiError } from '../lib/api'
import { goals, sampleCarousel, styles } from '../lib/carousel'
import { hasPlan } from '../lib/plans'
import { useStore } from '../lib/store'
import type { Carousel, CarouselGoal, CarouselRequest, CarouselStyle, CarouselSummary } from '../lib/types'
import { premiumAllowance, useMonthUsage } from '../lib/usage'
import { useMiraScreen } from '../lib/useMiraScreen'

const summaryOf = (c: Carousel): CarouselSummary => ({
  id: c.id,
  title: c.title,
  style: c.style,
  slideCount: c.slides.length,
  createdAt: c.createdAt,
})

const asApiError = (err: unknown) => (err instanceof ApiError ? err : new ApiError(0, 'Algo deu errado. Tente de novo.'))

// Carrossel sendo escrito agora. Fica fora da tela: sair do Criar não cancela o pedido, e quem volta antes de ele
// terminar continua esperando por ele (em vez de ver o formulário vazio e pedir outro). Vale só para a mesma conta.
let generation: { owner: string; promise: Promise<Carousel> } | null = null

/**
 * Criar: no Studio, a Luvela gera carrosséis para o Instagram. Nos outros planos, uma vitrine com um exemplo.
 * Ver, editar e apagar carrosséis que já existem vale em qualquer plano (quem saiu do Studio não perde nada).
 */
export function Create() {
  const { me, refreshNotices } = useStore()
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const openId = params.get('c')
  const company = me?.company.name ?? 'Sua empresa'

  const [list, setList] = useState<CarouselSummary[]>([])
  const [listFailed, setListFailed] = useState(false)
  const [listAttempt, setListAttempt] = useState(0)
  // Um rascunho por carrossel aberto nesta visita: reabrir continua dele (com o que falta salvar), sem buscar de novo.
  const [savers, setSavers] = useState(() => new Map<string, CarouselSaver>())
  const [missing, setMissing] = useState(false)
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState<ApiError | null>(null)
  const [ready, setReady] = useState<CarouselSummary | null>(null)
  const [toDelete, setToDelete] = useState<CarouselSummary | null>(null)
  const [confirming, setConfirming] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [listError, setListError] = useState<ApiError | null>(null)
  // Onde a pessoa está agora (a tela que sai na animação já vê o endereço novo) e se a tela ainda existe.
  const here = useRef({ pathname: location.pathname, openId })
  const alive = useRef(false)

  useEffect(() => {
    here.current = { pathname: location.pathname, openId }
  })

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
    }
  }, [])

  useEffect(() => {
    let current = true
    setListFailed(false)
    api
      .carousels()
      .then((res) => current && setList(res.carousels))
      .catch(() => current && setListFailed(true))
    return () => {
      current = false
    }
  }, [listAttempt])

  const saved = useCallback((c: Carousel) => {
    setList((all) => all.map((x) => (x.id === c.id ? summaryOf(c) : x)))
  }, [])

  const keep = useCallback(
    (c: Carousel) => setSavers((all) => (all.has(c.id) ? all : new Map(all).set(c.id, new CarouselSaver(c, saved)))),
    [saved],
  )

  const saver = openId ? savers.get(openId) : undefined
  // Com um carrossel aberto, a Luvela sabe qual é (o servidor confere o id e que ele é desta empresa).
  useMiraScreen(openId && !missing ? { screen: 'criar', entityType: 'carousel', entityId: openId } : 'criar')

  // Aberto por link (?c=) ou pela lista: busca o carrossel inteiro, a não ser que o rascunho dele já esteja aqui.
  useEffect(() => {
    if (!openId || saver) return
    let current = true
    setMissing(false)
    api
      .carousel(openId)
      .then((c) => current && keep(c))
      .catch(() => current && setMissing(true))
    return () => {
      current = false
    }
  }, [openId, saver, keep])

  const owner = me?.user.email ?? ''
  const followed = useRef<Promise<Carousel> | null>(null)
  // A franquia do "Capricho máximo" (só no Studio): o seletor fica desligado quando ela acaba no mês.
  const { data: usage, refresh: refreshUsage } = useMonthUsage(hasPlan(me?.plan, 'studio'))

  // Espera o carrossel ficar pronto e mostra onde a pessoa estiver: no Criar, abre (ou avisa); fora dele, nada.
  const follow = useCallback(
    async (promise: Promise<Carousel>) => {
      if (followed.current === promise) return // cada pedido é acompanhado uma vez só por tela
      followed.current = promise
      setGenerating(true)
      setError(null)
      setReady(null)
      try {
        const carousel = await promise
        // Quem saiu do Criar enquanto a Luvela escrevia não é puxado de volta: o carrossel aparece na lista depois.
        if (!alive.current || here.current.pathname !== '/criar') return
        keep(carousel)
        setList((all) => [summaryOf(carousel), ...all.filter((x) => x.id !== carousel.id)])
        // Abre o novo só se nada estiver aberto; se a pessoa abriu outro enquanto esperava, só avisa que ficou pronto.
        if (here.current.openId === null) setParams({ c: carousel.id })
        else setReady(summaryOf(carousel))
      } catch (err) {
        if (alive.current) setError(asApiError(err))
      } finally {
        if (alive.current) setGenerating(false)
      }
    },
    [keep, setParams],
  )

  // Voltou para o Criar com um carrossel ainda sendo escrito: continua esperando por ele.
  useEffect(() => {
    if (generation && generation.owner === owner) void follow(generation.promise)
  }, [owner, follow])

  const create = (request: CarouselRequest) => {
    const promise = api.createCarousel(request)
    const job = { owner, promise }
    generation = job
    promise
      .then(() => refreshNotices())
      .catch(() => undefined)
      .finally(() => {
        if (generation === job) generation = null
      })
    promise.then(refreshUsage, refreshUsage) // pronto ou recusado, o uso do mês pode ter mudado
    void follow(promise)
  }

  const askDelete = (c: CarouselSummary) => {
    setToDelete(c)
    setListError(null)
    setConfirming(true)
  }

  const remove = async () => {
    if (!toDelete) return
    setDeleting(true)
    try {
      await api.deleteCarousel(toDelete.id)
      setList((all) => all.filter((x) => x.id !== toDelete.id))
      setSavers((all) => {
        const rest = new Map(all)
        rest.delete(toDelete.id)
        return rest
      })
      if (ready?.id === toDelete.id) setReady(null)
      if (openId === toDelete.id) setParams({})
      void refreshNotices()
    } catch (err) {
      setListError(asApiError(err))
    } finally {
      setDeleting(false)
      setConfirming(false)
    }
  }

  return (
    <div className="scrollbar-thin h-full overflow-y-auto overflow-x-hidden">
      {/* Espaço embaixo para o fim da tela rolar para cima da Íris, que flutua no canto. */}
      <div className="mx-auto max-w-5xl px-4 pb-28 pt-8 sm:px-5">
        {ready && ready.id !== openId && (
          <p role="status" className="mb-4 flex flex-wrap items-center gap-x-2 rounded-2xl bg-emerald-50 px-4 py-2 text-sm text-emerald-900">
            <CircleCheck size={16} aria-hidden="true" />
            Seu carrossel “{ready.title}” ficou pronto.
            <Link to={`/criar?c=${ready.id}`} className="inline-flex min-h-11 items-center font-semibold underline">
              Abrir
            </Link>
          </p>
        )}

        {openId ? (
          missing ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <p className="font-semibold">Não achei esse carrossel</p>
              <Link to="/criar" className="inline-flex min-h-11 items-center text-sm font-medium text-mira-blue hover:underline">
                Voltar para o Criar
              </Link>
            </div>
          ) : saver ? (
            <CarouselEditor key={openId} saver={saver} company={company} />
          ) : (
            <CarouselSkeleton />
          )
        ) : hasPlan(me?.plan, 'studio') ? (
          <>
            <PageHeader
              title="Criar"
              subtitle="Me conte o tema e eu monto o carrossel com a cara da sua empresa, com legenda e hashtags prontas para postar."
            />
            <CarouselForm busy={generating} onSubmit={create} premium={premiumAllowance(usage)} />
            {error && <ErrorAlert error={error} className="mt-4" />}
            {generating && <CarouselSkeleton label={aiLabel(me, 'creative')} className="mt-4" />}
          </>
        ) : (
          <StudioInvite />
        )}

        {listFailed && (
          <Alert className="mt-6">
            Não consegui carregar seus carrosséis.{' '}
            <button
              type="button"
              onClick={() => setListAttempt((n) => n + 1)}
              className="inline-flex min-h-11 items-center font-semibold underline"
            >
              Tentar de novo
            </button>
          </Alert>
        )}
        {listError && <ErrorAlert error={listError} className="mt-6" />}
        {list.length > 0 && <CarouselList items={list} activeId={openId} onDelete={askDelete} />}
      </div>

      <Confirm
        open={confirming}
        title="Apagar este carrossel?"
        confirmLabel="Apagar"
        busyLabel="Apagando…"
        busy={deleting}
        danger
        onConfirm={() => void remove()}
        onClose={() => setConfirming(false)}
      >
        “{toDelete?.title}” sai da sua lista. As imagens que você já salvou continuam com você.
      </Confirm>
    </div>
  )
}

// O pedido que gerou o exemplo do convite: uma frase e um objetivo entram, as lâminas saem.
const samplePrompt: { topic: string; goal: CarouselGoal } = { topic: '5 dicas para cuidar do sorriso', goal: 'teach' }

/** Para quem ainda não tem o Studio: um carrossel de exemplo passando sozinho, o pedido que o gerou e o convite. */
function StudioInvite() {
  const [index, setIndex] = useState(0)
  const [style, setStyle] = useState<CarouselStyle>('mira')
  const goal = goals.find((g) => g.id === samplePrompt.goal)?.label

  return (
    <div className="flex flex-col items-center text-center">
      <span className="flex items-center gap-1.5 rounded-full bg-mira-ink/[.06] px-3 py-1 text-xs font-semibold text-mira-ink">
        <Sparkles size={13} aria-hidden="true" /> Plano Studio
      </span>
      <h1 className="mt-4 max-w-xl text-3xl font-bold tracking-tight sm:text-4xl">
        Crie <span className="brand-text">carrosséis</span> com a Luvela no plano Studio
      </h1>
      <p className="mt-3 max-w-xl text-[15px] text-mira-muted">
        Você me conta o tema e eu monto as lâminas com a cara da sua empresa, com legenda e hashtags prontas para postar.
      </p>

      <div className="mt-8 w-full max-w-[340px] text-left">
        <p className="text-center text-xs text-mira-muted">Um exemplo: você me pede assim e eu entrego isto.</p>
        {/* O pedido com a cara de uma mensagem do dono no chat; a resposta são as lâminas logo abaixo. */}
        <p className="mb-4 ml-auto mt-3 w-fit max-w-[85%] rounded-3xl rounded-br-lg bg-slate-100 px-4 py-2.5 text-[15px]">
          “{samplePrompt.topic}”
          <span className="mt-0.5 block text-xs font-medium text-mira-muted">Objetivo: {goal}</span>
        </p>
        <CarouselViewer
          label={sampleCarousel.title}
          slides={sampleCarousel.slides}
          style={style}
          company={sampleCarousel.company}
          index={index}
          onIndexChange={setIndex}
          autoplay
        />
        <div className="mt-5">
          <Choices legend="Veja nos três estilos" options={styles} value={style} onChange={setStyle} />
        </div>
      </div>

      <Link to="/planos" className="btn-primary mt-8 min-h-12 px-6 text-[15px]">
        Conhecer o Studio <ArrowRight size={16} />
      </Link>
      <p className="mt-2 text-xs text-mira-muted">{STUDIO_PRICE}/mês, com tudo do Pro.</p>
    </div>
  )
}
