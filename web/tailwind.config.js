import plugin from 'tailwindcss/plugin'

// Cores do app, tiradas da marca Luvela (brand/tokens/colors.json é a fonte; docs/MIRA_PRODUCT.md, seção 2). As duas
// listas viram variáveis CSS em :root (--mira-* e --luvela-*).
//
// `mira` é a base da interface (os nomes ficam, os valores seguem a marca): `ink` é a noite, a tinta da marca; `blue`
// (azul-texto) e `green` são só da interface (links, foco, informação, pontos, medidores, "pronto"), nunca da marca.
const mira = {
  blue: '#1D4ED8',
  green: '#10B981',
  ink: '#0B1530',
  bg: '#F5F8FC',
  card: '#FFFFFF',
  muted: '#5B6B86',
}

// `luvela`: as superfícies escuras da marca (anil-noite, anil), o luar, a luz (urucum no claro, chama no escuro; uma por
// tela), as cores para texto e foco sobre o escuro (`escuro-*`) e as de atenção (o ocre não se confunde com a luz).
const luvela = {
  'anil-noite': '#14215A',
  anil: '#1B2B6E',
  luar: '#F6EDD8',
  urucum: '#D9481C',
  'urucum-texto': '#A8380F',
  chama: '#F5A23A',
  apagado: '#5E5D56',
  'escuro-link': '#9DB8FF',
  'escuro-sucesso': '#4ADE9C',
  'escuro-apagado': '#AEB3C7',
  'atencao-texto': '#8A4B00',
  'atencao-grafico': '#A87A00',
  'atencao-fundo': '#FBF1D6',
}

/** As variáveis CSS de uma lista: `--{prefixo}-{nome}`. */
const cssVars = (prefix, colors) => Object.entries(colors).map(([name, value]) => [`--${prefix}-${name}`, value])

/** @type {import('tailwindcss').Config} */
export default {
  // O site de apresentação (src/site) tem o próprio Tailwind (tailwind.site.config.js): as classes dele não entram no
  // CSS do app.
  content: ['./index.html', './src/**/*.{ts,tsx}', '!./src/site/**'],
  theme: {
    extend: {
      colors: { mira, luvela },
      fontFamily: {
        sans: ['"Plus Jakarta Sans Variable"', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        // A voz da marca, só em quatro lugares (o título de entrar, a saudação do Início, o número do Cérebro e os
        // preços dos planos): brand/tokens/typography.md.
        serif: ['Newsreader', 'Georgia', '"Times New Roman"', 'serif'],
      },
      boxShadow: {
        soft: '0 1px 2px rgba(11,21,48,.04), 0 8px 24px -8px rgba(11,21,48,.12)',
        float: '0 2px 4px rgba(11,21,48,.04), 0 24px 48px -16px rgba(20,33,90,.26)',
      },
      transitionTimingFunction: {
        mira: 'cubic-bezier(0.22, 1, 0.36, 1)',
      },
      keyframes: {
        'fade-up': {
          '0%': { opacity: '0', transform: 'translateY(6px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'pulse-ring': {
          '0%': { transform: 'scale(1)', opacity: '.55' },
          '80%, 100%': { transform: 'scale(2.6)', opacity: '0' },
        },
      },
      animation: {
        'fade-up': 'fade-up .3s cubic-bezier(0.22, 1, 0.36, 1) both',
        'pulse-ring': 'pulse-ring 2s cubic-bezier(0.22, 1, 0.36, 1) infinite',
      },
    },
  },
  plugins: [
    plugin(({ addBase }) => {
      addBase({ ':root': Object.fromEntries([...cssVars('mira', mira), ...cssVars('luvela', luvela)]) })
    }),
  ],
}
