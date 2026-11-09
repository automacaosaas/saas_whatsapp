import { Sparkles } from 'lucide-react'
import { motion } from 'motion/react'

/**
 * Lâminas "respirando" enquanto o carrossel chega. Com `label` (o modo da IA, ex.: "Criação"), conta que a Mira
 * está escrevendo; sem ele, é só o carregamento de um carrossel que já existe.
 */
export function CarouselSkeleton({ label, className = '' }: { label?: string; className?: string }) {
  return (
    <div role="status" className={`rounded-3xl bg-white p-4 ring-1 ring-black/10 sm:p-6 ${className}`}>
      {label ? (
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-mira-teal/10 px-3 py-1 text-xs font-semibold text-teal-700">
            <Sparkles size={13} aria-hidden="true" /> {label}
          </span>
          <span className="text-mira-muted">Estou escrevendo as lâminas e a legenda. Pode levar um minutinho.</span>
        </p>
      ) : (
        <span className="sr-only">Carregando o carrossel</span>
      )}
      <div className={`flex gap-3 overflow-hidden ${label ? 'mt-4' : ''}`} aria-hidden="true">
        {[0, 1, 2].map((i) => (
          <motion.div
            key={i}
            className="flex aspect-[4/5] w-[46%] shrink-0 flex-col justify-end gap-2 rounded-2xl bg-gradient-to-br from-mira-blue/15 via-mira-teal/15 to-mira-green/20 p-4 sm:w-[30%]"
            animate={{ opacity: [0.45, 1, 0.45] }}
            transition={{ duration: 1.6, repeat: Infinity, delay: i * 0.2, ease: 'easeInOut' }}
          >
            <span className="h-3 w-4/5 rounded-full bg-white/80" />
            <span className="h-3 w-3/5 rounded-full bg-white/70" />
            <span className="mt-2 h-2 w-2/5 rounded-full bg-white/60" />
          </motion.div>
        ))}
      </div>
    </div>
  )
}
