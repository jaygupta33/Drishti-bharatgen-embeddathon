import { useEffect, useState } from 'react'
import { api } from '../api'
import type { Coverage } from '../types'

type Audit = Awaited<ReturnType<typeof api.audit>>

export default function About({ coverage }: { coverage: Coverage | null }) {
  const [audit, setAudit] = useState<Audit | null>(null)
  useEffect(() => { api.audit().then(setAudit).catch(() => setAudit(null)) }, [])
  const c = coverage
  return (
    <section className="about">
      <h2>What Drishti is</h2>
      <p>Drishti helps people find public places in India by describing what they remember or want to experience, in their own language. It retrieves and shows existing, sourced content. It does not write descriptions or travel advice.</p>

      <h2>The only AI model: BharatGen Param 2 Embedding</h2>
      <ul>
        <li><b>Indexing:</b> each indexed place has one standardized description built from its sources, embedded once with Param 2.</li>
        <li><b>Discover / Recall:</b> your query text is embedded with Param 2. Places that pass your confirmed filters are ranked by direct cosine similarity. There is no second ranking stage.</li>
        <li><b>Place Twin:</b> reuses the stored Param 2 vector of the reference place. No new model call is made.</li>
        <li><b>No model calls</b> for maps, filters, distances, clue questions, photos, evidence or feedback. These are ordinary code and licensed data.</li>
        <li>Similarity scores are raw cosine values, <b>not probabilities</b> of a correct identification.</li>
      </ul>
      {audit && <>
        <h3>Model-call audit (live from the server log; no raw text stored)</h3>
        <table className="tbl"><thead><tr><th>Purpose</th><th>Status</th><th>Calls</th><th>Texts</th><th>Tokens</th><th>Avg latency</th></tr></thead>
          <tbody>{audit.summary.map((r, i) => <tr key={i}><td>{r.purpose}</td><td>{r.status}</td><td>{r.calls}</td><td>{r.texts}</td><td>{r.tokens ?? 0}</td><td>{r.avg_latency_ms} ms</td></tr>)}</tbody></table>
      </>}

      <h2>Coverage (actual counts)</h2>
      {!c ? <p className="muted">Coverage unavailable.</p> : <>
        <p><b>{c.total_places}</b> places in the database; <b>{c.tiers.rich ?? 0}</b> have enough source text to be semantically searchable (<b>{c.indexed_vectors}</b> vectors in index {c.index_version ?? '—'}); {c.tiers.basic ?? 0} are basic records for browsing and name lookup only. {c.places_with_licensed_image} have an openly licensed photo; {c.places_with_mapped_nearby_features} have mapped nearby features. Built {c.built_at?.slice(0, 16).replace('T', ' ')} UTC.</p>
        <p className="muted small">A place outside this coverage cannot be found by memory search. Drishti should then say there is no reliable match, not give a confident wrong answer.</p>
        <div className="two">
          <table className="tbl"><thead><tr><th>State</th><th>All</th><th>Searchable</th></tr></thead>
            <tbody>{c.states.map(s => <tr key={s.state}><td>{s.state}</td><td>{s.places}</td><td>{s.rich}</td></tr>)}</tbody></table>
          <table className="tbl"><thead><tr><th>Category (searchable)</th><th>Places</th></tr></thead>
            <tbody>{c.categories.map(s => <tr key={s.category}><td>{s.label}</td><td>{s.places}</td></tr>)}</tbody></table>
        </div>
        <h3>Sources and licenses</h3>
        <table className="tbl"><thead><tr><th>Source</th><th>License</th><th>Attribution</th><th>Records</th></tr></thead>
          <tbody>{c.sources.map((s, i) => <tr key={i}><td>{s.kind}</td><td>{s.license}</td><td>{s.attribution}</td><td>{s.records}</td></tr>)}</tbody></table>
        <p className="small">Text from Wikivoyage and Wikipedia is reused under <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a> with links to the exact revision. Wikidata is CC0. Map data and distance computations use OpenStreetMap data, © OpenStreetMap contributors, <a href="https://opendatacommons.org/licenses/odbl/" target="_blank" rel="noopener noreferrer">ODbL</a>. Photos come from Wikimedia Commons, each with its own author and license. Drishti shows a photo only when its license is explicitly reusable.</p>
      </>}

      <h2>Privacy</h2>
      <ul>
        <li>Your query text is sent to BharatGen Param 2 to create an embedding. Drishti does not write it to logs or a database. During a Recall session only the query <i>vector</i> is held in memory for up to 30 minutes.</li>
        <li>Browser location is optional and used only for distance filtering. It is never sent to the model.</li>
        <li>“This is the place” feedback is stored anonymously without your query, and it never changes the index.</li>
        <li>Drishti covers public places only.</li>
      </ul>

      <h2>Known limitations</h2>
      <ul>
        <li>Coverage is limited to selected states and to places with Wikivoyage, Wikipedia or Wikidata content. Small local places are sparse.</li>
        <li>Distances are straight-line distances, not road distances or travel times. Drishti has no data on costs, crowds or opening status.</li>
        <li>Clue answers use only facts stored in our sources. Missing data means “unknown”, never “no”.</li>
        <li>Retrieval quality varies by language and phrasing. See the evaluation report in the repository for measured results and sample sizes.</li>
        <li>New searches need live access to the Param 2 API. If it is unavailable, Drishti says so and does not fall back to another model.</li>
      </ul>
    </section>
  )
}
