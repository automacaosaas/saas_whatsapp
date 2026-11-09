import { defineConfig, minimal2023Preset } from '@vite-pwa/assets-generator/config'

// Ícones do PWA gerados a partir da marca. Depois de mudar public/logo.svg, rode `npm run icons`.
// Mascarável e Apple ganham fundo teal (cor do meio do degradê): o sistema recorta as quinas e o ícone fica cheio.
const fill = { fit: 'contain', background: '#14B8A6' } as const

export default defineConfig({
  headLinkOptions: { preset: '2023' },
  preset: {
    ...minimal2023Preset,
    // Margem para o olho ficar dentro da área segura (círculo de 80%) de qualquer máscara.
    maskable: { ...minimal2023Preset.maskable, padding: 0.1, resizeOptions: fill },
    apple: { ...minimal2023Preset.apple, padding: 0, resizeOptions: fill },
    // Sem paleta reduzida: o degradê fica liso, sem faixas.
    png: { compressionLevel: 9 },
  },
  images: ['public/logo.svg'],
})
