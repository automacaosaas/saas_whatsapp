import plugin from 'tailwindcss/plugin'

// Paleta da Mira (docs/MIRA_PRODUCT.md, seção 2). A mesma lista vira as variáveis CSS --mira-* em :root.
const mira = {
  blue: '#2563EB',
  sky: '#38BDF8',
  teal: '#14B8A6',
  green: '#10B981',
  lime: '#A3E635',
  ink: '#0B1530',
  bg: '#F5F8FC',
  card: '#FFFFFF',
  muted: '#5B6B86',
}

/** @type {import('tailwindcss').Config} */
export default {
  // O site de apresentação (src/site) tem o próprio Tailwind (tailwind.site.config.js): as classes dele não entram no
  // CSS do app.
  content: ['./index.html', './src/**/*.{ts,tsx}', '!./src/site/**'],
  theme: {
    extend: {
      colors: { mira },
      fontFamily: {
        sans: ['"Plus Jakarta Sans Variable"', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 1px 2px rgba(11,21,48,.04), 0 8px 24px -8px rgba(11,21,48,.12)',
        float: '0 2px 4px rgba(11,21,48,.04), 0 24px 48px -16px rgba(30,64,175,.28)',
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
      addBase({ ':root': Object.fromEntries(Object.entries(mira).map(([name, value]) => [`--mira-${name}`, value])) })
    }),
  ],
}
