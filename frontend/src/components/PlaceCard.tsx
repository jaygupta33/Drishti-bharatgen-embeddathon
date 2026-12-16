import { safeUrl } from '../api'
import { t, type Lang } from '../i18n'
import type { Card } from '../types'

const fmtDist = (m: number) => (m === 0 ? 'inside' : m < 1000 ? `${m} m` : `${(m / 1000).toFixed(1)} km`)

export default function PlaceCard({ c, rank, lang, selected, onOpen, onSelect, onSimilar, onConfirm, qLabels }: {
  c: Card; rank: number; lang: Lang; selected: boolean; onOpen: () => void; onSelect: () => void
  onSimilar?: () => void; onConfirm?: () => void; qLabels?: Record<string, string>
}) {
  const img = c.image
  return (
    <article className={`card ${selected ? 'selected' : ''}`} onMouseEnter={onSelect}>
      <div className="thumb">
        {img ? <img src={safeUrl(img.thumb_url)} alt={c.name} loading="lazy" /> : <div className="ph" aria-label={t('noPhoto', lang)}>⛰</div>}
        <span className="rank">{rank}</span>
      </div>
      <div className="body">
        <h3><button className="linkish" onClick={onOpen}>{c.name}</button></h3>
        <div className="meta">
          <span className="chip">{c.category_label}</span>
          <span>{[c.destination !== c.name ? c.destination : null, c.state].filter(Boolean).join(', ')}</span>
          {c.distance_km != null && <span title="Straight-line distance, not road distance">≈ {c.distance_km} km (straight line{c.coord_approx ? ', to town centre' : ''})</span>}
          {c.coord_approx && <span className="approx" title="The source gives no exact coordinates. The pin marks the centre of the destination it is listed under.">approximate location: {c.destination} centre</span>}
        </div>
        {c.evidence && <p className="excerpt">“{c.evidence.excerpt.slice(0, 260)}{c.evidence.excerpt.length > 260 ? '…' : ''}” <span className="src">— {c.evidence.kind.startsWith('wikipedia') ? 'Wikipedia' : 'Wikivoyage'}</span></p>}
        {c.nearby.length > 0 && <p className="nearby">Mapped nearby: {c.nearby.map(n => `${n.name ?? n.feature_type.replace('_', ' ')} (${fmtDist(n.distance_m)})`).join(' · ')}</p>}
        {c.clues && (c.clues.matched.length + c.clues.contradicted.length + c.clues.unknown.length > 0) && (
          <div className="clues">
            {c.clues.matched.map(k => <span key={k} className="clue ok">✓ {qLabels?.[k] ?? k}</span>)}
            {c.clues.contradicted.map(k => <span key={k} className="clue bad">✗ {qLabels?.[k] ?? k}</span>)}
            {c.clues.unknown.map(k => <span key={k} className="clue unk">? {qLabels?.[k] ?? k}</span>)}
          </div>
        )}
        <div className="actions">
          <button onClick={onOpen}>{t('details', lang)}</button>
          {c.directions_url && <a href={safeUrl(c.directions_url)} target="_blank" rel="noopener noreferrer">{t('directions', lang)} ↗</a>}
          {onSimilar && <button onClick={onSimilar}>{t('similar', lang)}</button>}
          {onConfirm && <button className="confirm" onClick={onConfirm}>{t('thisIsIt', lang)}</button>}
        </div>
        {c.similarity != null && <details className="rankdetails"><summary>{t('rankingDetails', lang)}</summary>
          <p className="small">#{rank} · {t('similarity', lang)} (cosine) <span className="mono">{c.similarity.toFixed(4)}</span></p>
          <p className="muted small">{t('cosineNote', lang)}</p>
        </details>}
      </div>
    </article>
  )
}
