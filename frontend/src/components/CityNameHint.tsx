import { t, type Lang } from '../i18n'
import type { DetectedLocation } from '../types'

// Shown in Mumbai scope when the description names Mumbai itself. The scope switch already limits results to
// Mumbai, and naming the city pulls results toward general city pages (measured 17 Dec in English, Hindi and Tamil:
// "a quiet place to meditate in Mumbai" -> North Mumbai first; without "in Mumbai" -> Global Vipassana Pagoda first).
// The button only edits the user's own text, visibly, and searches again; it never changes ranking.
export const MUMBAI_IDS = new Set(['wd-Q1156'])

export function mentionsScopeCity(found: DetectedLocation[] | undefined, scope: string): DetectedLocation | null {
  if (scope !== 'mumbai') return null
  return (found || []).find(d => d.place_id && MUMBAI_IDS.has(d.place_id)) || null
}

// Words that only link the city name to the sentence ("in Mumbai", "मुंबई में", "மும்பை மை").
const LINK_BEFORE = new Set(['in', 'near', 'at', 'around', 'of', 'from'])
const LINK_AFTER = new Set(['में', 'मे', 'mein', 'me', 'mai', 'mai,', 'मध्ये', 'मधे', 'मै', 'மை', 'மே', 'மேம்', 'ல'])

export function removeCity(text: string, matched: string): string {
  const m = matched.toLowerCase()
  const toks = text.split(/\s+/).filter(Boolean)
  const i = toks.findIndex(w => w.toLowerCase().includes(m))
  if (i < 0) return text
  let a = i, b = i
  const bare = (w?: string) => (w || '').toLowerCase().replace(/[.,;!?]+$/, '')
  if (LINK_BEFORE.has(bare(toks[a - 1]))) a -= 1
  if (LINK_AFTER.has(bare(toks[b + 1]))) b += 1
  const out = [...toks.slice(0, a), ...toks.slice(b + 1)].join(' ')
  return out.replace(/\s+([,.;!?])/g, '$1').replace(/^[\s,.;]+|[\s,;]+$/g, '').replace(/,\s*,/g, ',')
}

export default function CityNameHint({ lang, hit, query, onFix }:
  { lang: Lang; hit: DetectedLocation; query: string; onFix: (text: string) => void }) {
  const fixed = removeCity(query, hit.matched || hit.name)
  return (
    <div className="hint" role="note">
      <b>{t('cityHintTitle', lang).replaceAll('{x}', hit.matched || hit.name)}</b> {t('cityHintBody', lang)}{' '}
      {fixed !== query && fixed.length >= 2 && <button className="btn small" onClick={() => onFix(fixed)}>{t('cityHintButton', lang)}</button>}
    </div>
  )
}
