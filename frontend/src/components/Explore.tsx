import { useContext, useEffect, useState } from 'react'
import { api, safeUrl } from '../api'
import { t, type Lang } from '../i18n'
import { ScopeContext } from '../scope'
import type { Card, Coverage } from '../types'
import MapView from './MapView'

// Start screen: browse the places in the current scope on a map before searching. No model call and no relevance
// ranking (photo first, then A to Z); search results replace this view.
export default function Explore({ lang, coverage, onOpen }: { lang: Lang; coverage: Coverage | null; onOpen: (id: string) => void }) {
  const scope = useContext(ScopeContext)
  const [cat, setCat] = useState('')
  const [cards, setCards] = useState<Card[]>([])
  const [total, setTotal] = useState<number | null>(null)
  const [sel, setSel] = useState<string | null>(null)
  useEffect(() => { setCat('') }, [scope])
  useEffect(() => {
    let live = true
    api.browse(scope, cat).then(r => { if (live) { setCards(r.results); setTotal(r.total) } }).catch(() => { if (live) { setCards([]); setTotal(null) } })
    return () => { live = false }
  }, [scope, cat])
  const cats = scope === 'mumbai'
    ? (coverage?.mumbai?.categories ?? []).map(c => ({ category: c.category, label: c.label, n: c.searchable }))
    : (coverage?.categories ?? []).map(c => ({ category: c.category, label: c.label, n: c.places }))
  const top = cats.filter(c => c.category !== 'destination' && c.category !== 'activity').slice(0, 10)
  const open = (id: string) => { setSel(id); onOpen(id) }
  return (
    <section className="explore" aria-label={t('exploreTitle', lang)}>
      <div className="explore-head">
        <div>
          <h2>{scope === 'mumbai' ? t('exploreMumbai', lang) : t('exploreAll', lang)}</h2>
          <p className="muted small">{total !== null && <><b>{total}</b> {t('explorePlaces', lang)} · </>}{t('exploreOrder', lang)}</p>
        </div>
        <div className="cat-chips" role="group" aria-label={t('exploreTitle', lang)}>
          <button className={cat === '' ? 'on' : ''} onClick={() => setCat('')}>{t('everything', lang)}</button>
          {top.map(c => <button key={c.category} className={cat === c.category ? 'on' : ''} onClick={() => setCat(c.category)}>{c.label} <span className="n">{c.n}</span></button>)}
        </div>
      </div>
      <div className="results">
        <div className="tiles">
          {cards.map(c => (
            <button key={c.place_id} className={'tile' + (sel === c.place_id ? ' selected' : '')} onClick={() => open(c.place_id)}
              onMouseEnter={() => setSel(c.place_id)}>
              {c.image ? <img src={safeUrl(c.image.thumb_url)} alt="" loading="lazy" title={`${c.image.author} · ${c.image.license}`} />
                : <div className="ph">⛰</div>}
              <span className="tile-body">
                <b>{c.name}</b>
                <span className="tile-meta"><span className="chip">{c.category_label}</span> {(c.destination ?? c.state ?? '').replace('Mumbai/', '')}</span>
                {c.image && <span className="credit">{t('photo', lang)}: {c.image.author} · {c.image.license}</span>}
              </span>
            </button>
          ))}
        </div>
        <div className="mapwrap"><MapView cards={cards} selected={sel} onSelect={open} lang={lang} /></div>
      </div>
    </section>
  )
}
