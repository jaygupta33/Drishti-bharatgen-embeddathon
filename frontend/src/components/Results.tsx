import { useState, type ReactNode } from 'react'
import { t, type Lang } from '../i18n'
import type { BBox, Card, DetectedLocation, ResultState } from '../types'
import MapView from './MapView'
import PlaceCard from './PlaceCard'

export function StateBanner({ s, lang, onForce }: { s: ResultState; lang?: Lang; onForce?: () => void }) {
  if (s.state === 'unclear_input') {
    return <div className="state no_reliable_match" role="status">
      <p>{t('unclearInput', lang ?? 'en')}</p>
      {onForce && <button type="button" className="ghost small" onClick={onForce}>{t('showAnyway', lang ?? 'en')}</button>}
    </div>
  }
  return <div className={`state ${s.state}`} role="status">{s.message}</div>
}

// Deterministic place-name detection result: a suggestion only. Nothing is filtered until the user says yes.
export function DetectedChips({ lang, found, onApply, onDismiss }: { lang: Lang; found: DetectedLocation[] | undefined; onApply: (d: DetectedLocation) => void; onDismiss: () => void }) {
  if (!found || found.length === 0) return null
  return (
    <div className="detected" role="status">
      {found.map(d => (
        <p key={d.type + d.name}>
          {t(d.certainty === 'uncertain' ? 'detectedUnsure' : d.type === 'state' ? 'detectedState' : 'detectedStated', lang).replaceAll('{x}', d.name)}{' '}
          <button type="button" onClick={() => onApply(d)}>{t('yesApply', lang)}</button>
        </p>
      ))}
      <button type="button" className="ghost small" onClick={onDismiss}>{t('noThanks', lang)}</button>
    </div>
  )
}

export default function Results({ lang, cards, header, origin, reference, onOpen, onSimilar, onConfirm, qLabels, onSearchArea }: {
  lang: Lang; cards: Card[]; header?: ReactNode; origin?: { lat: number; lon: number } | null; reference?: Card | null
  onOpen: (id: string) => void; onSimilar?: (id: string) => void; onConfirm?: (id: string) => void; qLabels?: Record<string, string>
  onSearchArea?: (b: BBox) => void
}) {
  const [sel, setSel] = useState<string | null>(null)
  const [mobileMap, setMobileMap] = useState(false)
  return (
    <div className="results">
      <div className="mobile-toggle">
        <button className={!mobileMap ? 'on' : ''} onClick={() => setMobileMap(false)}>{t('list', lang)}</button>
        <button className={mobileMap ? 'on' : ''} onClick={() => setMobileMap(true)}>{t('map', lang)}</button>
      </div>
      <div className={`list ${mobileMap ? 'hide-mobile' : ''}`}>
        {header}
        {cards.map((c, i) => (
          <PlaceCard key={c.place_id} c={c} rank={i + 1} lang={lang} selected={sel === c.place_id}
            onSelect={() => setSel(c.place_id)} onOpen={() => onOpen(c.place_id)}
            onSimilar={onSimilar ? () => onSimilar(c.place_id) : undefined}
            onConfirm={onConfirm ? () => onConfirm(c.place_id) : undefined} qLabels={qLabels} />
        ))}
      </div>
      <div className={`mapwrap ${mobileMap ? '' : 'hide-mobile'}`}>
        <MapView cards={cards} selected={sel} onSelect={id => { setSel(id); onOpen(id) }} origin={origin} reference={reference} lang={lang} onSearchArea={onSearchArea} />
      </div>
    </div>
  )
}
