import { useContext, useMemo, useState } from 'react'
import { api, ApiError } from '../api'
import FilterBar, { emptyFilters, toApiFilters, type FilterState } from '../components/FilterBar'
import QueryHint from '../components/QueryHint'
import CityNameHint, { mentionsScopeCity } from '../components/CityNameHint'
import Results, { DetectedChips, StateBanner } from '../components/Results'
import { EXAMPLES, EXAMPLES_MUMBAI, t, type Lang } from '../i18n'
import { ScopeContext } from '../scope'
import type { Answer, BBox, Coverage, DetectedLocation, RecallResponse } from '../types'

// Long Memory Search: Param 2 Embedding reads at most 2048 tokens (instruction included). 5000 characters stays
// under that for every script measured on the endpoint (romanised Hinglish is densest: ~2.5 chars/token); the server
// also checks the API-reported token count and asks the user to shorten instead of silently truncating.
const MAX_RECALL_CHARS = 5000
const estTokens = (s: string) => {
  if (!s) return 0
  const latin = (s.match(/[A-Za-z]/g) ?? []).length / s.length
  return Math.ceil(s.length / (latin > 0.5 ? 2.5 : 3.4)) + 8 // conservative estimate; the server reports the exact count
}

export default function Recall({ lang, coverage, onOpen, gate }: { lang: Lang; coverage: Coverage | null; onOpen: (id: string) => void; gate: () => boolean }) {
  const scope = useContext(ScopeContext)
  const [q, setQ] = useState('')
  const [f, setF] = useState<FilterState>(emptyFilters)
  const [region, setRegion] = useState('')
  const [certainty, setCertainty] = useState<'sure' | 'unsure'>('unsure')
  const [searched, setSearched] = useState('')
  const [res, setRes] = useState<RecallResponse | null>(null)
  const [answers, setAnswers] = useState<Answer[]>([])
  const [strict, setStrict] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  const [note, setNote] = useState<string | null>(null)

  const qLabels = useMemo(() => Object.fromEntries(answers.map(a => [a.key, `${a.text} → ${a.answer === 'yes' ? t('yes', lang) : t('no', lang)}`])), [answers, lang])

  const [hideDetected, setHideDetected] = useState(false)
  const run = async (text = q, filters = f, reg = region, cert = certainty, force = false) => {
    if (!gate() || text.trim().length < 2) return
    setBusy(true); setErr(null); setAnswers([]); setNote(null)
    try { setRes(await api.recall(text, toApiFilters({ ...filters, state: '' }), reg || null, cert, lang, force)); setSearched(text) }
    catch (e) { setErr((e as ApiError).message); setRes(null) } finally { setBusy(false) }
  }
  const applyDetected = async (d: DetectedLocation) => {
    setHideDetected(true)
    if (d.type === 'state' || !d.place_id) {
      // a remembered region: "sure" narrows to it; an uncertain mention only offers the region view (reversible)
      const cert = d.certainty === 'stated' ? 'sure' : 'unsure'
      setRegion(d.state); setCertainty(cert); run(q, f, d.state, cert); return
    }
    try {
      const c = await api.place(d.place_id)
      const nf: FilterState = { ...f, originMode: 'place', originPlace: c, radius: f.radius || '50' }
      setF(nf); run(q, nf)
    } catch (e) { setErr((e as ApiError).message) }
  }
  const searchArea = (b: BBox) => { const nf = { ...f, bbox: b }; setF(nf); run(q, nf) }
  const refine = async (next: Answer[], view = res?.view ?? 'global') => {
    if (!res) return
    setBusy(true); setErr(null)
    try {
      const r = await api.refine(res.session_id, next.map(({ key, answer, strict }) => ({ key, answer, strict })), view, lang)
      setRes(r); setAnswers(next)
    } catch (e) { setErr((e as ApiError).message) } finally { setBusy(false) }
  }
  const answer = (key: string, text: string, a: Answer['answer']) => refine([...answers, { key, text, answer: a, strict: a !== 'unknown' && strict }])
  const confirm = async (pid: string | null, verdict: string) => {
    try { const r = await api.feedback('recall', pid, verdict); setNote(r.note) } catch (e) { setNote((e as ApiError).message) }
  }

  return (
    <section>
      <form className="searchbox" onSubmit={e => { e.preventDefault(); setHideDetected(false); run() }}>
        <label htmlFor="rq" className="big-label">{t('recallHint', lang)}</label>
        <div className="row">
          <textarea id="rq" dir="auto" rows={q.length > 300 ? 8 : 3} maxLength={MAX_RECALL_CHARS} value={q} onChange={e => setQ(e.target.value)}
            aria-describedby="rq-len"
            onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); setHideDetected(false); run() } }} />
          <button type="submit" disabled={busy}>{busy ? t('searching', lang) : t('search', lang)}</button>
        </div>
        <p id="rq-len" className={`muted small len-meter${q.length > MAX_RECALL_CHARS * 0.9 ? ' warn' : ''}`} aria-live="polite">
          {q.length} / {MAX_RECALL_CHARS} {t('chars', lang)} · {t('aboutTokens', lang)} {estTokens(q)} / 2048 {t('tokens', lang)}
          {res?.input_tokens && <> · {t('lastSearchUsed', lang)} {res.input_tokens.used}</>}
          {q.length >= MAX_RECALL_CHARS && <> · {t('shortenMemory', lang)}</>}
        </p>
        {q.length > 400 && <p className="muted small long-tip">{t('longMemoryTip', lang)}</p>}
        <div className="examples"><span className="muted small">{t('examples', lang)}:</span>
          {(scope === 'mumbai' ? EXAMPLES_MUMBAI.recall as typeof EXAMPLES.recall : EXAMPLES.recall).map(x => <button type="button" key={x.text} onClick={() => { setQ(x.text); setHideDetected(false); run(x.text) }}><small>{x.lang}{x.missing ? ` · ${t('missingExample', lang)}` : ''}</small> {x.text}</button>)}
        </div>
        <div className="region-row">
          <label>{t('remembered', lang)}
            <select value={region} onChange={e => setRegion(e.target.value)}>
              <option value="">—</option>
              {coverage?.states.map(s => <option key={s.state} value={s.state}>{s.state}</option>)}
            </select>
          </label>
          {region && <div className="seg" role="radiogroup">
            <button type="button" className={certainty === 'unsure' ? 'on' : ''} onClick={() => setCertainty('unsure')}>{t('unsure', lang)}</button>
            <button type="button" className={certainty === 'sure' ? 'on' : ''} onClick={() => setCertainty('sure')}>{t('sure', lang)}</button>
          </div>}
        </div>
      </form>
      <details className="more-filters"><summary>{t('filters', lang)}</summary><FilterBar lang={lang} f={f} set={setF} coverage={coverage} showState={false} /></details>
      {err && <p className="error" role="alert">{err}</p>}
      {res && <Results lang={lang} cards={res.results} onOpen={onOpen} qLabels={qLabels} onConfirm={pid => confirm(pid, 'this_is_the_place')} onSearchArea={searchArea}
        header={<>
          {!hideDetected && !region && <DetectedChips lang={lang} found={(res.detected_locations || []).filter(d => d !== mentionsScopeCity(res.detected_locations, scope))} onApply={applyDetected} onDismiss={() => setHideDetected(true)} />}
          <StateBanner s={res} lang={lang} onForce={() => run(searched, f, region, certainty, true)} />
          {res.state !== 'unclear_input' && <>{mentionsScopeCity(res.detected_locations, scope) && <CityNameHint lang={lang} hit={mentionsScopeCity(res.detected_locations, scope)!} query={searched}
            onFix={text => { setQ(text); run(text) }} />}
          <QueryHint lang={lang} query={searched} cards={res.results} />
          <div className="refine">
            <p className="counts"><b>{res.remaining}</b> {t('candidates', lang)} in the top-{res.pool_size} pool
              {res.removed_by_strict_clues > 0 && <> · {res.removed_by_strict_clues} hidden by your certain answers</>} · {res.eligible_count} of {res.indexed_count} indexed places searched</p>
            {res.region && <div className="seg">
              <button className={res.view === 'global' ? 'on' : ''} onClick={() => refine(answers, 'global')}>{t('globalView', lang)}</button>
              <button className={res.view === 'region' ? 'on' : ''} onClick={() => refine(answers, 'region')}>{t('regionView', lang)} ({res.region}: {res.region_indexed_count})</button>
            </div>}
            {res.next_questions.length > 0 && <div className="questions">
              <h3>{t('narrow', lang)}</h3>
              {res.next_questions.slice(0, 1).map(qq => (
                <div key={qq.key} className="question">
                  <p>{qq.text}</p>
                  <p className="muted small">Among current candidates: {qq.candidates_yes} verified yes · {qq.candidates_no} verified no · {qq.candidates_unknown} unknown (unknowns are never removed)</p>
                  <div className="btns">
                    <button disabled={busy} onClick={() => answer(qq.key, qq.text, 'yes')}>{t('yes', lang)}</button>
                    <button disabled={busy} onClick={() => answer(qq.key, qq.text, 'no')}>{t('no', lang)}</button>
                    <button disabled={busy} onClick={() => answer(qq.key, qq.text, 'unknown')}>{t('dontRemember', lang)}</button>
                  </div>
                  <label className="small"><input type="checkbox" checked={strict} onChange={e => setStrict(e.target.checked)} /> {t('strict', lang)}</label>
                </div>
              ))}
            </div>}
            {res.next_questions.length === 0 && answers.length > 0 && res.remaining > 1 &&
              <p className="muted small">{t('noMoreQuestions', lang)}</p>}
            {answers.length > 0 && <div className="answered">
              <ul>{answers.map((a, i) => <li key={i}>{a.text} — <b>{a.answer === 'yes' ? t('yes', lang) : a.answer === 'no' ? t('no', lang) : t('dontRemember', lang)}</b>{a.strict ? ' (certain)' : ''}</li>)}</ul>
              <button onClick={() => refine(answers.slice(0, -1))}>{t('undo', lang)}</button> <button onClick={() => refine([])}>{t('reset', lang)}</button>
            </div>}
            <p><button className="ghost" onClick={() => confirm(null, 'not_found')}>{t('notFound', lang)}</button></p>
            {note && <p className="muted small" role="status">{note}</p>}
          </div></>}
        </>} />}
    </section>
  )
}
