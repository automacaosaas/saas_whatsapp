import { useEffect, useState } from 'react'

/**
 * A hora de agora, renovada a cada `everyMs` enquanto `enabled`. Serve para textos como "verifiquei há 2 min"
 * continuarem certos entre uma verificação e outra, sem esperar outro motivo para a tela redesenhar.
 */
export function useNow(enabled = true, everyMs = 30_000): Date {
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    if (!enabled) return
    const id = setInterval(() => setNow(new Date()), everyMs)
    return () => clearInterval(id)
  }, [enabled, everyMs])

  return now
}
