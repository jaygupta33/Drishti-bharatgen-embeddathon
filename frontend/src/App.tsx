import { useEffect, useState } from 'react'
import { api } from './api'
import PlaceDetail from './components/PlaceDetail'
import { t, type Lang } from './i18n'
import About from './pages/About'
import Discover from './pages/Discover'
import Recall from './pages/Recall'
import Twin from './pages/Twin'
import type { Card, Coverage } from './types'
import { ScopeContext, getScope, setScopeGlobal, type Scope } from './scope'

type Tab = 'discover' | 'recall' | 'twin' | 'about'

export default function App() {
  const [tab, setTab] = useState<Tab>('discover')
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('pata.lang') as Lang) || 'en')
  const [coverage, setCoverage] = useState<Coverage | null>(null)
  const [scope, setScope] = useState<Scope>(getScope())
  const changeScope = (s: Scope) => { setScopeGlobal(s); setScope(s) }
  const [health, setHealth] = useState<Awaited<ReturnType<typeof api.health>> | null>(null)
  const [detail, setDetail] = useState<string | null>(null)
  const [twinRef, setTwinRef] = useState<Card | null>(null)
  const [ack, setAck] = useState(() => sessionStorage.getItem('pata.ack') === '1')
  const [needAck, setNeedAck] = useState(false)

  useEffect(() => { localStorage.setItem('pata.lang', lang); document.documentElement.lang = lang }, [lang])
  useEffect(() => {
    api.coverage().then(setCoverage).catch(() => setCoverage(null))
    api.health().then(setHealth).catch(() => setHealth(null))
  }, [])
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === 'Escape') setDetail(null) }
    window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k)
  }, [])

  const twinOn = health?.features?.twin !== false  // organizer disable switch (server-side PATA_FEATURE_TWIN)
  const gate = () => { if (ack) return true; setNeedAck(true); return false }
  const openSimilar = async (id: string) => {
    setDetail(null)
    try { const d = await api.place(id); setTwinRef(d); setTab('twin') } catch { /* ignore */ }
  }

  return (
    <div className="app">
      <header>
        <div className="brand">
          <svg width="28" height="28" viewBox="0 0 32 32" aria-hidden="true"><path d="M16 2c-5.5 0-10 4.3-10 9.7C6 19 16 30 16 30s10-11 10-18.3C26 6.3 21.5 2 16 2z" fill="#2f5d46" /><circle cx="16" cy="12" r="4" fill="#f4efe6" /></svg>
          <div><h1>Pata</h1><p>{t('tagline', lang)}</p></div>
        </div>
        <nav aria-label="Main">
          {(['discover', 'recall', 'twin', 'about'] as Tab[]).filter(k => k !== 'twin' || twinOn).map(k => (
            <button key={k} className={tab === k ? 'on' : ''} aria-current={tab === k ? 'page' : undefined} onClick={() => setTab(k)}>{t(k, lang)}</button>
          ))}
        </nav>
        <div className="lang" role="group" aria-label="Interface language">
          {(['en', 'hi', 'mr'] as Lang[]).map(l => <button key={l} className={lang === l ? 'on' : ''} onClick={() => setLang(l)}>{l === 'en' ? 'EN' : l === 'hi' ? 'हिं' : 'मरा'}</button>)}
        </div>
      </header>

      {health && (!health.index.loaded || !health.param2.configured) && (
        <div className="state no_reliable_match" role="alert">
          {!health.index.loaded && <>Semantic index not available: {health.index.error}. </>}
          {!health.param2.configured && <>Param 2 API is not configured, so new semantic searches cannot run. Pata has no fallback model.</>}
        </div>
      )}
      {(!ack || needAck) && (
        <div className={`privacy ${needAck ? 'attention' : ''}`} role="note">
          <p>{t('privacy', lang)}</p>
          <button onClick={() => { setAck(true); setNeedAck(false); sessionStorage.setItem('pata.ack', '1') }}>{t('understood', lang)}</button>
        </div>
      )}
      {tab !== 'about' && (
        <div className="scope-row" role="radiogroup" aria-label={t('scopeLabel', lang)}>
          <span className="small muted">{t('scopeLabel', lang)}:</span>
          <div className="seg">
            <button role="radio" aria-checked={scope === 'mumbai'} className={scope === 'mumbai' ? 'on' : ''} onClick={() => changeScope('mumbai')}>{t('scopeMumbai', lang)}</button>
            <button role="radio" aria-checked={scope === 'all'} className={scope === 'all' ? 'on' : ''} onClick={() => changeScope('all')}>{t('scopeAll', lang)}</button>
          </div>
        </div>
      )}
      {coverage && tab !== 'about' && (
        <p className="coverage-line">{scope === 'mumbai' && coverage.mumbai
          ? t('mumbaiLine', lang).replace('{n}', String(coverage.mumbai.searchable))
          : t('coverageLine', lang).replace('{n}', String(coverage.indexed_vectors)).replace('{states}', coverage.states.filter(s => s.rich > 0).map(s => s.state).join(', '))} <button className="linkish" onClick={() => setTab('about')}>{t('howItWorks', lang)}</button></p>
      )}

      <ScopeContext.Provider value={scope}>
      <main>
        <div hidden={tab !== 'discover'}><Discover lang={lang} coverage={coverage} onOpen={setDetail} onSimilar={twinOn ? openSimilar : undefined} gate={gate} /></div>
        <div hidden={tab !== 'recall'}><Recall lang={lang} coverage={coverage} onOpen={setDetail} gate={gate} /></div>
        <div hidden={tab !== 'twin' || !twinOn}><Twin lang={lang} coverage={coverage} onOpen={setDetail} initial={twinRef} /></div>
        {tab === 'about' && <About coverage={coverage} />}
      </main>
      </ScopeContext.Provider>
      {detail && <PlaceDetail id={detail} lang={lang} onClose={() => setDetail(null)} onSimilar={twinOn ? openSimilar : undefined} />}
      <footer>Pata · BharatGen Embeddathon 2026 prototype · Data: Wikivoyage, Wikipedia (CC BY-SA), Wikidata (CC0), © OpenStreetMap contributors (ODbL), Wikimedia Commons · Distances are straight-line.</footer>
    </div>
  )
}
