import { useState, type ReactNode } from 'react'
import { t, type Lang } from '../i18n'
import type { Card, ResultState } from '../types'
import MapView from './MapView'
import PlaceCard from './PlaceCard'

export function StateBanner({ s }: { s: ResultState }) {
  return <div className={`state ${s.state}`} role="status">{s.message}</div>
}

export default function Results({ lang, cards, header, origin, reference, onOpen, onSimilar, onConfirm, qLabels }: {
  lang: Lang; cards: Card[]; header?: ReactNode; origin?: { lat: number; lon: number } | null; reference?: Card | null
  onOpen: (id: string) => void; onSimilar?: (id: string) => void; onConfirm?: (id: string) => void; qLabels?: Record<string, string>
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
        <MapView cards={cards} selected={sel} onSelect={id => { setSel(id); onOpen(id) }} origin={origin} reference={reference} />
      </div>
    </div>
  )
}
