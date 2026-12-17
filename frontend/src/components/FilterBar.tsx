import { useEffect, useState } from 'react'
import { api } from '../api'
import { t, type Lang } from '../i18n'
import type { BBox, Card, Coverage, Filters } from '../types'

// Kind filter (user-visible, always shown). Default = places + towns: on both DEV splits it removed generic
// activity listings from the top results without losing any target (evaluation/results/experiments_dev_*).
export const KIND_OPTIONS: { value: string; kinds: string[] | null; label: 'kindDefault' | 'kindAll' | 'kindDest' | 'kindPlace' | 'kindActivity' | 'kindArea' }[] = [
  { value: 'places_towns', kinds: ['place', 'destination'], label: 'kindDefault' },
  { value: 'all', kinds: null, label: 'kindAll' },
  { value: 'destination', kinds: ['destination'], label: 'kindDest' },
  { value: 'place', kinds: ['place'], label: 'kindPlace' },
  { value: 'activity', kinds: ['activity'], label: 'kindActivity' },
  { value: 'area', kinds: ['area'], label: 'kindArea' },
]
export type FilterState = { originMode: 'none' | 'gps' | 'place'; gps: { lat: number; lon: number } | null; originPlace: Card | null; radius: string; category: string; state: string; kind: string; bbox: BBox | null; neighbourhood?: string }
export const emptyFilters: FilterState = { originMode: 'none', gps: null, originPlace: null, radius: '', category: '', state: '', kind: 'places_towns', bbox: null }

import { ScopeContext, getScope } from '../scope'
import { useContext } from 'react'

export function toApiFilters(f: FilterState): Filters {
  const out: Filters = {}
  if (f.originMode === 'gps' && f.gps) out.origin = f.gps
  if (f.originMode === 'place' && f.originPlace) out.origin_place_id = f.originPlace.place_id
  const r = parseFloat(f.radius)
  if ((out.origin || out.origin_place_id) && r > 0) out.radius_km = r
  if (f.category) out.categories = [f.category]
  if (f.state) out.states = [f.state]
  const k = KIND_OPTIONS.find(o => o.value === f.kind)
  if (k?.kinds) out.kinds = k.kinds
  if (f.bbox) out.bbox = f.bbox
  out.scope = getScope()
  if (out.scope === 'mumbai' && f.neighbourhood) out.neighbourhoods = [f.neighbourhood]
  return out
}
export function originOf(f: FilterState) {
  if (f.originMode === 'gps') return f.gps
  if (f.originMode === 'place' && f.originPlace) return { lat: f.originPlace.lat, lon: f.originPlace.lon }
  return null
}

export function PlacePicker({ lang, value, onChange, richOnly = false, requireIndexed = false, placeholder }: { lang: Lang; value: Card | null; onChange: (c: Card | null) => void; richOnly?: boolean; requireIndexed?: boolean; placeholder?: string }) {
  const [q, setQ] = useState(value?.name ?? '')
  const [opts, setOpts] = useState<Card[]>([])
  useEffect(() => {
    if (!q.trim() || q === value?.name) { setOpts([]); return }
    const h = setTimeout(() => api.lookup(q, richOnly).then(r => setOpts(r.results)).catch(() => setOpts([])), 200)
    return () => clearTimeout(h)
  }, [q]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="picker">
      <input value={q} onChange={e => { setQ(e.target.value); if (value) onChange(null) }} placeholder={placeholder ?? t('typeName', lang)} aria-label={placeholder ?? t('typeName', lang)} />
      {opts.length > 0 && <ul className="opts" role="listbox">{opts.map(o => (
        <li key={o.place_id}><button disabled={requireIndexed && o.indexed === false} aria-disabled={requireIndexed && o.indexed === false}
          onClick={() => { if (requireIndexed && o.indexed === false) return; onChange(o); setQ(o.name); setOpts([]) }}>
          <b>{o.name}</b> <span className="muted small">{o.matched_name && o.matched_name !== o.name ? `“${o.matched_name}” · ` : ''}{o.category_label}, {o.state}</span>
          {o.indexed === false && <span className="chip browse" title={t('browseOnlyWhy', lang)}>{t('browseOnly', lang)}</span>}
        </button></li>))}</ul>}
    </div>
  )
}

export default function FilterBar({ lang, f, set, coverage, showRadius = true, showState = true }: { lang: Lang; f: FilterState; set: (f: FilterState) => void; coverage: Coverage | null; showRadius?: boolean; showState?: boolean }) {
  const scope = useContext(ScopeContext)
  const [gpsErr, setGpsErr] = useState<string | null>(null)
  const [gpsBusy, setGpsBusy] = useState(false)
  const askGps = () => {
    setGpsErr(null)
    if (!navigator.geolocation) { setGpsErr(t('gpsUnsupported', lang)); return }
    setGpsBusy(true)
    navigator.geolocation.getCurrentPosition(
      p => { setGpsBusy(false); set({ ...f, originMode: 'gps', gps: { lat: +p.coords.latitude.toFixed(4), lon: +p.coords.longitude.toFixed(4) } }) },
      e => { setGpsBusy(false); setGpsErr(t(e.code === 1 ? 'gpsDenied' : e.code === 3 ? 'gpsTimeout' : 'gpsUnavailable', lang)) },
      { timeout: 10000, maximumAge: 300000 })
  }
  return (
    <fieldset className="filters">
      <legend>{t('filters', lang)}</legend>
      {showRadius && <label>{t('from', lang)}
        <select value={f.originMode} onChange={e => { const m = e.target.value as FilterState['originMode']; if (m === 'gps') askGps(); else set({ ...f, originMode: m }) }}>
          <option value="none">{t('noOrigin', lang)}</option>
          <option value="gps">{t('myLocation', lang)}{f.gps ? ' ✓' : ''}</option>
          <option value="place">{t('knownPlace', lang)}</option>
        </select>
      </label>}
      {showRadius && f.originMode === 'place' && <PlacePicker lang={lang} value={f.originPlace} onChange={c => set({ ...f, originPlace: c })} placeholder="e.g. Mumbai, Pune, Jaipur" />}
      {showRadius && f.originMode !== 'none' && <label>{t('within', lang)}
        <input type="number" min={1} max={3000} inputMode="numeric" value={f.radius} onChange={e => set({ ...f, radius: e.target.value })} placeholder="e.g. 150" />
      </label>}
      <label>{t('category', lang)}
        <select value={f.category} onChange={e => set({ ...f, category: e.target.value })}>
          <option value="">{t('anyType', lang)}</option>
          {coverage?.categories.map(c => <option key={c.category} value={c.category}>{c.label} ({c.places})</option>)}
        </select>
      </label>
      <label>{t('kind', lang)}
        <select value={f.kind} onChange={e => set({ ...f, kind: e.target.value })}>
          {KIND_OPTIONS.map(o => <option key={o.value} value={o.value}>{t(o.label, lang)}</option>)}
        </select>
      </label>
      {scope === 'mumbai' && coverage?.mumbai && <label>{t('neighbourhood', lang)}
        <select value={f.neighbourhood ?? ''} onChange={e => set({ ...f, neighbourhood: e.target.value })}>
          <option value="">{t('anyNeighbourhood', lang)}</option>
          {coverage.mumbai.neighbourhoods.map(n => <option key={n.name} value={n.name}>{n.name.replace('Mumbai/', '')} ({n.searchable})</option>)}
        </select>
      </label>}
      {showState && scope !== 'mumbai' && <label>{t('state', lang)}
        <select value={f.state} onChange={e => set({ ...f, state: e.target.value })}>
          <option value="">{t('anyState', lang)}</option>
          {coverage?.states.map(s => <option key={s.state} value={s.state}>{s.state} ({s.rich})</option>)}
        </select>
      </label>}
      {f.bbox && <p className="chip-row"><span className="chip on">{t('mapAreaFilter', lang)}</span>
        <button type="button" className="ghost small" onClick={() => set({ ...f, bbox: null })}>{t('removeFilter', lang)}</button></p>}
      {gpsBusy && <p className="muted small" role="status">{t('gpsAsking', lang)}</p>}
      {gpsErr && <p className="error small" role="alert">{gpsErr}</p>}
      {f.originMode === 'gps' && f.gps && <p className="muted small" role="status">{t('gpsOk', lang)}</p>}
    </fieldset>
  )
}
