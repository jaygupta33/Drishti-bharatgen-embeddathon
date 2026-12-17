import { useContext, useState } from 'react'
import { api, ApiError } from '../api'
import FilterBar, { emptyFilters, originOf, toApiFilters, type FilterState } from '../components/FilterBar'
import Explore from '../components/Explore'
import QueryHint from '../components/QueryHint'
import CityNameHint, { mentionsScopeCity } from '../components/CityNameHint'
import Results, { DetectedChips, StateBanner } from '../components/Results'
import { EXAMPLES, EXAMPLES_MUMBAI, t, type Lang } from '../i18n'
import { ScopeContext } from '../scope'
import type { BBox, Coverage, DetectedLocation, SearchResponse } from '../types'

export default function Discover({ lang, coverage, onOpen, onSimilar, gate }: { lang: Lang; coverage: Coverage | null; onOpen: (id: string) => void; onSimilar?: (id: string) => void; gate: () => boolean }) {
  const scope = useContext(ScopeContext)
  const [q, setQ] = useState('')
  const [f, setF] = useState<FilterState>(emptyFilters)
  const [searched, setSearched] = useState('')
  const [res, setRes] = useState<SearchResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [hideDetected, setHideDetected] = useState(false)
  const run = async (text = q, filters = f, force = false) => {
    if (!gate() || text.trim().length < 2) return
    setBusy(true); setErr(null)
    try { setRes(await api.discover(text, toApiFilters(filters), lang, force)); setSearched(text) } catch (e) { setErr((e as ApiError).message); setRes(null) } finally { setBusy(false) }
  }
  const setAndRun = (nf: FilterState) => { setF(nf); setHideDetected(true); run(q, nf) }
  const applyDetected = async (d: DetectedLocation) => {
    if (d.type === 'state' || !d.place_id) { setAndRun({ ...f, state: d.state }); return }
    try {
      const c = await api.place(d.place_id)
      setAndRun({ ...f, originMode: 'place', originPlace: c, radius: f.radius || '50' })
    } catch (e) { setErr((e as ApiError).message) }
  }
  const searchArea = (b: BBox) => setAndRun({ ...f, bbox: b })
  return (
    <section>
      <form className="searchbox" onSubmit={e => { e.preventDefault(); setHideDetected(false); run() }}>
        <label htmlFor="dq" className="big-label">{t('discoverHint', lang)}</label>
        <div className="row">
          <textarea id="dq" dir="auto" rows={2} maxLength={1000} value={q} onChange={e => setQ(e.target.value)}
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); setHideDetected(false); run() } }} />
          <button type="submit" disabled={busy}>{busy ? t('searching', lang) : t('search', lang)}</button>
        </div>
        <div className="examples"><span className="muted small">{t('examples', lang)}:</span>
          {(scope === 'mumbai' ? EXAMPLES_MUMBAI.discover as typeof EXAMPLES.discover : EXAMPLES.discover).map(x => <button type="button" key={x.text} onClick={() => { setQ(x.text); setHideDetected(false); run(x.text) }}><small>{x.lang}</small> {x.text}</button>)}
        </div>
      </form>
      <FilterBar lang={lang} f={f} set={setF} coverage={coverage} />
      {err && <p className="error" role="alert">{err}</p>}
      {!res && <Explore lang={lang} coverage={coverage} onOpen={onOpen} />}
      {res && <Results lang={lang} cards={res.results} origin={originOf(f)} onOpen={onOpen} onSimilar={onSimilar} onSearchArea={searchArea}
        header={<>
          {!hideDetected && <DetectedChips lang={lang} found={(res.detected_locations || []).filter(d => d !== mentionsScopeCity(res.detected_locations, scope))} onApply={applyDetected} onDismiss={() => setHideDetected(true)} />}
          <StateBanner s={res} lang={lang} onForce={() => run(searched, f, true)} />
          {res.state !== 'unclear_input' && <>{mentionsScopeCity(res.detected_locations, scope) && <CityNameHint lang={lang} hit={mentionsScopeCity(res.detected_locations, scope)!} query={searched}
            onFix={text => { setQ(text); run(text) }} />}
          <QueryHint lang={lang} query={searched} cards={res.results} />
          <p className="muted small">Ranked by direct cosine similarity among {res.eligible_count} of {res.indexed_count} indexed places that pass your confirmed filters. {res.distance_note ?? ''}</p></>}
        </>} />}
    </section>
  )
}
