import { useEffect, useState } from 'react'
import { api } from '../api'
import { t, type Lang } from '../i18n'
import type { Card, Coverage, Filters } from '../types'

export type FilterState = { originMode: 'none' | 'gps' | 'place'; gps: { lat: number; lon: number } | null; originPlace: Card | null; radius: string; category: string; state: string }
export const emptyFilters: FilterState = { originMode: 'none', gps: null, originPlace: null, radius: '', category: '', state: '' }

export function toApiFilters(f: FilterState): Filters {
  const out: Filters = {}
  if (f.originMode === 'gps' && f.gps) out.origin = f.gps
  if (f.originMode === 'place' && f.originPlace) out.origin_place_id = f.originPlace.place_id
  const r = parseFloat(f.radius)
  if ((out.origin || out.origin_place_id) && r > 0) out.radius_km = r
  if (f.category) out.categories = [f.category]
  if (f.state) out.states = [f.state]
  return out
}
export function originOf(f: FilterState) {
  if (f.originMode === 'gps') return f.gps
  if (f.originMode === 'place' && f.originPlace) return { lat: f.originPlace.lat, lon: f.originPlace.lon }
  return null
}

export function PlacePicker({ lang, value, onChange, richOnly = false, placeholder }: { lang: Lang; value: Card | null; onChange: (c: Card | null) => void; richOnly?: boolean; placeholder?: string }) {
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
        <li key={o.place_id}><button onClick={() => { onChange(o); setQ(o.name); setOpts([]) }}>
          <b>{o.name}</b> <span className="muted small">{o.matched_name && o.matched_name !== o.name ? `“${o.matched_name}” · ` : ''}{o.category_label}, {o.state}</span>
        </button></li>))}</ul>}
    </div>
  )
}

export default function FilterBar({ lang, f, set, coverage, showRadius = true, showState = true }: { lang: Lang; f: FilterState; set: (f: FilterState) => void; coverage: Coverage | null; showRadius?: boolean; showState?: boolean }) {
  const [gpsErr, setGpsErr] = useState<string | null>(null)
  const askGps = () => {
    setGpsErr(null)
    if (!navigator.geolocation) { setGpsErr('Location not available in this browser.'); return }
    navigator.geolocation.getCurrentPosition(
      p => set({ ...f, originMode: 'gps', gps: { lat: +p.coords.latitude.toFixed(4), lon: +p.coords.longitude.toFixed(4) } }),
      () => setGpsErr('Location permission denied. You can pick a known place instead.'), { timeout: 10000 })
  }
  return (
    <fieldset className="filters">
      <legend>{t('filters', lang)}</legend>
      {showRadius && <label>{t('from', lang)}
        <select value={f.originMode} onChange={e => { const m = e.target.value as FilterState['originMode']; if (m === 'gps') askGps(); else set({ ...f, originMode: m }) }}>
          <option value="none">{t('noOrigin', lang)}</option>
          <option value="gps">{t('myLocation', lang)}{f.gps ? ' ✓' : ''}</option>
          <option value="place">Known place…</option>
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
      {showState && <label>{t('state', lang)}
        <select value={f.state} onChange={e => set({ ...f, state: e.target.value })}>
          <option value="">{t('anyState', lang)}</option>
          {coverage?.states.map(s => <option key={s.state} value={s.state}>{s.state} ({s.rich})</option>)}
        </select>
      </label>}
      {gpsErr && <p className="error small">{gpsErr}</p>}
      {f.originMode === 'gps' && f.gps && <p className="muted small">Your location is used only in this server request for distance filtering. It is never sent to the embedding model.</p>}
    </fieldset>
  )
}
