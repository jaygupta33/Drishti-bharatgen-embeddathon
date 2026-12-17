// Light/dark theme. With no stored choice the system preference is followed (and followed live if it changes);
// a click stores an explicit choice. index.html applies the same rule before first paint, so there is no flash.
export type Theme = 'light' | 'dark'
const KEY = 'drishti.theme'
const mq = () => window.matchMedia('(prefers-color-scheme: dark)')
export const stored = (): Theme | null => (localStorage.getItem(KEY) as Theme | null)
export const current = (): Theme => stored() ?? (mq().matches ? 'dark' : 'light')
export function apply(t: Theme) {
  document.documentElement.dataset.theme = t
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', t === 'dark' ? '#0c1311' : '#f4f1ea')
}
export function choose(t: Theme) { localStorage.setItem(KEY, t); apply(t) }
export function followSystem(onChange: (t: Theme) => void) {
  const m = mq()
  const h = () => { if (!stored()) { const t: Theme = m.matches ? 'dark' : 'light'; apply(t); onChange(t) } }
  m.addEventListener('change', h)
  return () => m.removeEventListener('change', h)
}
