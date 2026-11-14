import plugin from 'tailwindcss/plugin'
import { COLORS, FONTS, MOTION, SHADOWS } from './src/site/brand.ts'

// Tailwind do site de apresentação (v2). O site.css aponta para cá com `@config`; o app continua com o
// tailwind.config.js (que ignora src/site). Só lê o site e o rosto do robô (a única peça do app que o site usa); os
// tokens vêm de src/site/brand.ts.

const kebab = (name) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)
const stack = (font) => font.stack.split(',').map((family) => family.trim())

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './src/site/**/*.{ts,tsx}',
    './src/components/robot/**/*.{ts,tsx}',
    // Testes e a folha do kit (uma página de conferência, fora do site) não põem classe no CSS da página.
    '!./src/**/*.test.{ts,tsx}',
    '!./src/site/ui/kit/**',
  ],
  theme: {
    extend: {
      // `bg-noite`, `text-luar`, `text-escuro-apagado`, `bg-canvas-fundo`, `border-linha-forte`…
      colors: Object.fromEntries(Object.entries(COLORS).map(([name, value]) => [kebab(name), value])),
      fontFamily: {
        serif: stack(FONTS.serif),
        sans: stack(FONTS.sans),
        mono: stack(FONTS.mono),
      },
      // `shadow-1`, `shadow-2`, `shadow-3`, `shadow-noite` (spec 4.4). Os objetos do kit já trazem a sombra certa.
      boxShadow: { 1: SHADOWS.s1, 2: SHADOWS.s2, 3: SHADOWS.s3, noite: SHADOWS.noite },
      // `ease-ui`, `ease-morph`, `ease-pop`.
      transitionTimingFunction: { ui: MOTION.easeCss, morph: MOTION.morphCss, pop: MOTION.popCss },
    },
  },
  plugins: [
    // `fino:` = ponteiro fino com hover (tilt, lanterna, paralaxe): `fino:hover:rotate-0`.
    plugin(({ addVariant }) => {
      addVariant('fino', '@media (hover: hover) and (pointer: fine)')
      // `alto:` = janela larga E alta (a partir de 1024 × 950): só aí os celulares de "A Luvela em ação" crescem para
      // 300 × 620. Numa janela mais baixa ficam em 262 × 540, e o seletor, os aparelhos e a legenda cabem numa tela.
      addVariant('alto', '@media (min-width: 1024px) and (min-height: 950px)')
    }),
  ],
}
