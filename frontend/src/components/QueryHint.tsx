import { t, type Lang } from '../i18n'
import type { Card } from '../types'

// Guidance only: it never changes the results or their order. Shown when the searched text is short (under 5 words)
// or when the top 5 scores are nearly tied (within 0.02 cosine), because both make the order among them unreliable.
// Example (17 Dec): "koi dhyan karne ki jagha" gave near-tied scores; "dhyan karne ki shaant jagah" put the
// meditation pagoda first.
export const SHORT_WORDS = 5
export const NEAR_TIE = 0.02

export default function QueryHint({ lang, query, cards }: { lang: Lang; query: string; cards: Card[] }) {
  const words = query.trim().split(/\s+/).filter(Boolean).length
  const sims = cards.slice(0, 5).map(c => c.similarity).filter((s): s is number => typeof s === 'number')
  const tied = sims.length >= 5 && Math.max(...sims) - Math.min(...sims) < NEAR_TIE
  if (words >= SHORT_WORDS && !tied) return null
  return (
    <div className="hint" role="note">
      <b>{tied ? t('hintTiedTitle', lang) : t('hintShortTitle', lang)}</b> {t('hintBody', lang)}
    </div>
  )
}
