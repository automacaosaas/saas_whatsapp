/** Uma promessa que o teste resolve (ou rejeita) na hora que quiser: serve para segurar uma resposta do servidor. */
export function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (reason: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

/** Espera de verdade (o tempo do "salvar sozinho" e afins), para testes que não usam relógio falso. */
export const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))
