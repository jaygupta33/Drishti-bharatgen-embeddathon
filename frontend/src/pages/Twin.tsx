import { useEffect, useState } from 'react'
import { api, ApiError } from '../api'
import FilterBar, { PlacePicker, emptyFilters, originOf, toApiFilters, type FilterState } from '../components/FilterBar'
import Results from '../components/Results'
import { t, type Lang } from '../i18n'
import type { Card, Coverage, SearchResponse } from '../types'

export default function Twin({ lang, coverage, onOpen, initial }: { lang: Lang; coverage: Coverage | null; onOpen: (id: string) => void; initial: Card | null }) {
  const [ref, setRef] = useState<Card | null>(initial)
  const [f, setF] = useState<FilterState>(emptyFilters)
  const [same, setSame] = useState(true)
  const [res, setRes] = useState<(SearchResponse & { reference: Card; note: string }) | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const run = async (r = ref, filters = f) => {
    if (!r) return
    setBusy(true); setErr(null)
    try { setRes(await api.similar(r.place_id, toApiFilters(filters), same)) } catch (e) { setErr((e as ApiError).message); setRes(null) } finally { setBusy(false) }
  }
  useEffect(() => { if (initial) { setRef(initial); run(initial) } }, [initial?.place_id]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <section>
      <div className="searchbox">
        <label className="big-label">{t('referencePlace', lang)}</label>
        <div className="row">
          <PlacePicker lang={lang} value={ref} onChange={setRef} requireIndexed placeholder="e.g. Manali, Hampi, Munnar, Lonavala" />
          <button disabled={!ref || busy} onClick={() => run()}>{busy ? t('searching', lang) : t('findTwins', lang)}</button>
        </div>
        <label className="small"><input type="checkbox" checked={same} onChange={e => setSame(e.target.checked)} /> {t('sameType', lang)}</label>
        <p className="muted small">Place Twin compares the stored Param 2 embedding of the place’s source description with other indexed places. No new text is sent to the model.</p>
      </div>
      <FilterBar lang={lang} f={f} set={setF} coverage={coverage} />
      {err && <p className="error" role="alert">{err}</p>}
      {res && <Results lang={lang} cards={res.results} origin={originOf(f)} reference={res.reference} onOpen={onOpen}
        onSearchArea={b => { const nf = { ...f, bbox: b }; setF(nf); run(ref, nf) }}
        header={<>
          <div className="state possible">{res.note}</div>
          <p className="muted small">Similar to <b>{res.reference.name}</b> ({res.reference.category_label}, {res.reference.state}); {res.eligible_count} eligible indexed places. {res.distance_note ?? ''}</p>
        </>} />}
    </section>
  )
}
