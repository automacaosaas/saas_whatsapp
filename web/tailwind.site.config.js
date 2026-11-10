import appConfig from './tailwind.config.js'
import { COLORS, FONTS, MOTION } from './src/site/brand.ts'

// Tailwind do site de apresentação (docs/MIRA_SITE.md, anexo A.1.1). O site.css aponta para cá com `@config`; o app
// continua com o tailwind.config.js (que ignora src/site). Reaproveita o tema do app (as cenas imitam o app com as
// classes dele: mira-blue, shadow-float, ease-mira) e soma os tokens de brand.ts.

const kebab = (name) => name.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`)
const stack = (font) => font.stack.split(',').map((family) => family.trim())

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './src/site/**/*.{ts,tsx}',
    './src/components/robot/**/*.{ts,tsx}',
    // Peças do app que as cenas podem usar (docs/MIRA_SITE.md, seção 9.1: o olho do app e a marca "por voz").
    './src/components/MiraOrb.tsx',
    './src/components/VoiceMark.tsx',
    // Testes ficam de fora: classe que só aparece num teste não vai para o CSS da página.
    '!./src/**/*.test.{ts,tsx}',
  ],
  theme: {
    extend: {
      ...appConfig.theme.extend,
      colors: {
        ...appConfig.theme.extend.colors,
        // `bg-site-canvas`, `text-site-ink`, `border-site-line-strong`… As seções também podem escrever o valor
        // direto (`bg-[#E8E7E1]`); os dois caminhos dão a mesma cor.
        site: Object.fromEntries(Object.entries(COLORS).map(([name, value]) => [kebab(name), value])),
      },
      fontFamily: {
        serif: stack(FONTS.serif),
        sans: stack(FONTS.sans),
        mono: stack(FONTS.mono),
      },
      transitionTimingFunction: {
        ...appConfig.theme.extend.transitionTimingFunction,
        morph: MOTION.morphCss,
      },
      keyframes: {
        ...appConfig.theme.extend.keyframes,
        // A luz da antena quando o robô ouve (docs/MIRA_SITE.md, seção 6.3): 1 → 1,35 → 1.
        'site-pulse': { '0%, 100%': { transform: 'scale(1)' }, '50%': { transform: 'scale(1.35)' } },
        // O anel de "attention": sai da luz e some (1 → 1,6).
        'site-ring': { '0%': { transform: 'scale(1)', opacity: '.6' }, '100%': { transform: 'scale(1.6)', opacity: '0' } },
        // Revelar ao entrar na tela (seção 2.5): opacidade + 8 px.
        'site-reveal': { '0%': { opacity: '0', transform: 'translateY(8px)' }, '100%': { opacity: '1', transform: 'none' } },
      },
      animation: {
        ...appConfig.theme.extend.animation,
        'site-pulse': `site-pulse 900ms ${MOTION.easeCss} 1`,
        'site-ring': `site-ring 1200ms ${MOTION.easeCss} 1`,
        'site-reveal': `site-reveal 350ms ${MOTION.easeCss} both`,
      },
    },
  },
  plugins: appConfig.plugins,
}
