/**
 * Caminhos que são do backend, nunca telas do app. Igual a BACKEND_PREFIXES em app/core/web_build.py (um teste
 * confere): o service worker não troca a navegação para eles pelo index.html.
 */
export const BACKEND_PREFIXES = ['/api', '/webhook', '/webhooks', '/health', '/docs', '/redoc', '/openapi.json']

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** O próprio caminho e o que vem abaixo dele ("/docs", "/docs/x", "/docs?x"), como `is_backend_path` no servidor. */
export const navigateFallbackDenylist = BACKEND_PREFIXES.map((prefix) => new RegExp(`^${escape(prefix)}(?:[/?]|$)`))
