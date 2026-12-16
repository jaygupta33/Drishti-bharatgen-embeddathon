import { useState } from 'react'
import { api, ApiError } from '../api'
import FilterBar, { emptyFilters, originOf, toApiFilters, type FilterState } from '../components/FilterBar'
import Results, { StateBanner } from '../components/Results'
import { EXAMPLES, t, type Lang } from '../i18n'
import type { Coverage, SearchResponse } from '../types'

export default function Discover({ lang, coverage, onOpen, onSimilar, gate }: { lang: Lang; coverage: Coverage | null; onOpen: (id: string) => void; onSimilar: (id: string) => void; gate: () => boolean }) {
  const [q, setQ] = useState('')
  const [f, setF] = useState<FilterState>(emptyFilters)
  const [res, setRes] = useState<SearchResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const run = async (text = q) => {
    if (!gate() || text.trim().length < 2) return
    setBusy(true); setErr(null)
    try { setRes(await api.discover(text, toApiFilters(f), lang)) } catch (e) { setErr((e as ApiError).message); setRes(null) } finally { setBusy(false) }
  }
  return (
    <section>
      <form className="searchbox" onSubmit={e => { e.preventDefault(); run() }}>
        <label htmlFor="dq" className="big-label">{t('discoverHint', lang)}</label>
        <div className="row">
          <textarea id="dq" rows={2} maxLength={1000} value={q} onChange={e => setQ(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); run() } }} />
          <button type="submit" disabled={busy}>{busy ? t('searching', lang) : t('search', lang)}</button>
        </div>
        <div className="examples"><span className="muted small">{t('examples', lang)}:</span>
          {EXAMPLES.discover.map(x => <button type="button" key={x.text} onClick={() => { setQ(x.text); run(x.text) }}><small>{x.lang}</small> {x.text}</button>)}
        </div>
      </form>
      <FilterBar lang={lang} f={f} set={setF} coverage={coverage} />
      {err && <p className="error" role="alert">{err}</p>}
      {res && <Results lang={lang} cards={res.results} origin={originOf(f)} onOpen={onOpen} onSimilar={onSimilar}
        header={<>
          <StateBanner s={res} />
          <p className="muted small">Ranked by direct cosine similarity among {res.eligible_count} of {res.indexed_count} indexed places that pass your confirmed filters. {res.distance_note ?? ''}</p>
        </>} />}
    </section>
  )
}
