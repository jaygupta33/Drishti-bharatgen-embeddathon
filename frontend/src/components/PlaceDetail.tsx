import { useEffect, useRef, useState } from 'react'
import { api, safeUrl } from '../api'
import { t, type Lang } from '../i18n'
import type { Detail } from '../types'

const LICENSE_NOTE: Record<string, string> = {
  wikivoyage_listing: 'Wikivoyage listing', wikivoyage_lead: 'Wikivoyage introduction', wikivoyage_understand: 'Wikivoyage “Understand”',
  wikipedia_intro: 'Wikipedia introduction', wikipedia_native_intro: 'Wikipedia (Hindi / Marathi / Tamil) introduction', wikipedia_sections: 'Wikipedia description sections', wikidata: 'Wikidata (structured)', openstreetmap: 'OpenStreetMap (computed distances)',
}

export default function PlaceDetail({ id, lang, onClose, onSimilar }: { id: string; lang: Lang; onClose: () => void; onSimilar?: (id: string) => void }) {
  const [d, setD] = useState<Detail | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { setD(null); setErr(null); api.place(id).then(setD).catch(e => setErr(e.message)) }, [id])
  // accessibility: move focus into the dialog, keep Tab inside it, and restore focus on close
  const closeRef = useRef<HTMLButtonElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const prev = document.activeElement as HTMLElement | null
    closeRef.current?.focus()
    const trap = (e: KeyboardEvent) => {
      if (e.key !== 'Tab' || !boxRef.current) return
      const f = boxRef.current.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), summary, [tabindex]:not([tabindex="-1"])')
      if (!f.length) return
      const first = f[0], last = f[f.length - 1]
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus() }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', trap)
    return () => { document.removeEventListener('keydown', trap); prev?.focus?.() }
  }, [])
  return (
    <div className="drawer" role="dialog" aria-modal="true" aria-label={d ? d.name : 'Place details'}>
      <div className="drawer-inner" ref={boxRef}>
        <button className="close" ref={closeRef} onClick={onClose} aria-label={t('close', lang)}>✕</button>
        {err && <p className="error" role="alert">{err}</p>}
        {!d && !err && <p className="muted" role="status">Loading…</p>}
        {d && <>
          <h2>{d.name}</h2>
          <p className="meta"><span className="chip">{d.category_label}</span> {[d.destination !== d.name ? d.destination : null, d.state, 'India'].filter(Boolean).join(', ')}</p>
          {d.images[0] ? (
            <figure>
              <img src={safeUrl(d.images[0].thumb_url)} alt={d.name} />
              <figcaption>Photo: {d.images[0].author} · <a href={safeUrl(d.images[0].license_url ?? undefined)} target="_blank" rel="noopener noreferrer">{d.images[0].license}</a> · <a href={safeUrl(d.images[0].file_page)} target="_blank" rel="noopener noreferrer">Wikimedia Commons</a></figcaption>
            </figure>
          ) : <div className="ph big">{t('noPhoto', lang)}</div>}
          <div className="actions">
            {d.directions_url && <a className="btn" href={safeUrl(d.directions_url)} target="_blank" rel="noopener noreferrer">{t('directions', lang)} ↗</a>}
            {!d.coord_approx && <a className="btn ghost" href={`https://www.openstreetmap.org/?mlat=${d.lat}&mlon=${d.lon}#map=15/${d.lat}/${d.lon}`} target="_blank" rel="noopener noreferrer">OpenStreetMap ↗</a>}
            {onSimilar && d.indexed && <button className="btn ghost" onClick={() => onSimilar(d.place_id)}>{t('similar', lang)}</button>}
          </div>

          <h3>Verified facts and what is unknown</h3>
          <table className="facts"><tbody>
            {d.attributes.map(a => (
              <tr key={a.key}>
                <td>{a.question[lang] ?? a.question.en}</td>
                <td className={a.value === true ? 'ok' : a.value === false ? 'bad' : 'unk'}>{a.value === true ? 'Yes' : a.value === false ? 'No' : 'Unknown'}</td>
                <td className="muted small">{a.method ? a.method.replace(/_/g, ' ') : 'no evidence in our sources'}</td>
              </tr>
            ))}
            {d.elevation_m != null && <tr><td>Elevation</td><td>{Math.round(d.elevation_m)} m</td><td className="muted small">Wikidata P2044</td></tr>}
            <tr><td>Coordinates</td><td>{d.coord_approx ? <b>Approximate: centre of {d.destination}</b> : `${d.lat.toFixed(5)}, ${d.lon.toFixed(5)}`}</td><td className="muted small">{d.coord_approx ? 'The source gives no exact location. Nearby-feature facts are not computed for this place.' : d.coord_source.replace(/_/g, ' ')}</td></tr>
          </tbody></table>

          {d.landmarks.length > 0 && <>
            <h3>Mapped features nearby</h3>
            <ul className="lm">{d.landmarks.slice(0, 10).map(l => (
              <li key={l.osm_ref}><a href={`https://www.openstreetmap.org/${l.osm_ref}`} target="_blank" rel="noopener noreferrer">{l.name ?? '(unnamed)'}</a> — {l.feature_type.replace(/_/g, ' ')}, {l.distance_m === 0 ? 'inside mapped area' : `${l.distance_m >= 1000 ? (l.distance_m / 1000).toFixed(1) + ' km' : l.distance_m + ' m'}`} <span className="muted small">(straight line, {l.method.replace(/_/g, ' ')})</span></li>
            ))}</ul>
            <p className="muted small">OpenStreetMap coverage is incomplete: a feature missing here may still exist.</p>
          </>}

          <h3>Source evidence</h3>
          {d.sources.filter(s => s.excerpt).map(s => (
            <blockquote key={s.source_id}>
              <p>{s.excerpt}</p>
              <footer>{LICENSE_NOTE[s.kind] ?? s.kind} · <a href={safeUrl(s.url)} target="_blank" rel="noopener noreferrer">{s.title}{s.section ? ` § ${s.section}` : ''}</a> · {s.attribution} · {s.license} · retrieved {s.retrieved_at?.slice(0, 10)}</footer>
            </blockquote>
          ))}

          {d.aliases.length > 0 && <>
            <h3>Other names</h3>
            <p className="aliases">{Array.from(new Map(d.aliases.map(a => [a.text, a])).values()).slice(0, 30).map(a => <span key={a.text + a.language} className="chip" title={a.kind}>{a.text} <small>{a.language}</small></span>)}</p>
          </>}

          <details>
            <summary>Exactly what text was embedded with Param 2</summary>
            <p className="small mono">{d.embedded_text ?? 'Not in the semantic index (too little source text). Available for browsing and name lookup only.'}</p>
          </details>
          <p className="muted small">Data completeness (not used for ranking): {d.data_completeness ?? 'n/a'} · Category method: {d.category_method?.replace(/_/g, ' ')}</p>
        </>}
      </div>
    </div>
  )
}
