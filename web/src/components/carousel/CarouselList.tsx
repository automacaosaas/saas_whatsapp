import { Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { styles } from '../../lib/carousel'
import { timeAgo } from '../../lib/time'
import type { CarouselSummary } from '../../lib/types'
import { Stagger, StaggerItem } from '../Stagger'

interface Props {
  items: CarouselSummary[]
  activeId: string | null
  onDelete: (carousel: CarouselSummary) => void
}

/** Carrosséis já criados: abrir para editar e salvar as imagens, ou apagar. */
export function CarouselList({ items, activeId, onDelete }: Props) {
  return (
    <section aria-labelledby="carousels-title" className="mt-10">
      <h2 id="carousels-title" className="text-sm font-semibold text-mira-muted">
        Seus carrosséis
      </h2>
      <Stagger className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
        {items.map((c) => (
          <StaggerItem
            key={c.id}
            className={`flex items-center gap-1 rounded-2xl bg-white py-1.5 pl-2 pr-1 ring-1 transition-shadow hover:shadow-soft ${
              c.id === activeId ? 'ring-2 ring-mira-ink' : 'ring-black/10'
            }`}
          >
            <Link
              to={`/criar?c=${c.id}`}
              aria-current={c.id === activeId ? 'page' : undefined}
              className="flex min-h-11 min-w-0 flex-1 items-center gap-3 rounded-xl px-1 py-1"
            >
              <span
                aria-hidden="true"
                className={`h-12 w-[38px] shrink-0 rounded-lg ${styles.find((s) => s.id === c.style)?.swatch ?? 'bg-luvela-luar ring-1 ring-inset ring-black/10'}`}
              />
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">{c.title}</span>
                <span className="block text-xs text-mira-muted">
                  {c.slideCount} lâminas · {timeAgo(new Date(c.createdAt))}
                </span>
              </span>
            </Link>
            <button
              type="button"
              onClick={() => onDelete(c)}
              aria-label={`Apagar ${c.title}`}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-slate-500 transition-colors hover:bg-red-50 hover:text-red-600"
            >
              <Trash2 size={17} />
            </button>
          </StaggerItem>
        ))}
      </Stagger>
    </section>
  )
}
