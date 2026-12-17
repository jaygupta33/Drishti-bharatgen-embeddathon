import { MORE_LANGS } from './i18n_more'
import { useEffect, useState } from 'react'
import { api } from './api'
import PlaceDetail from './components/PlaceDetail'
import { t, type Lang } from './i18n'
import Discover from './pages/Discover'
import Recall from './pages/Recall'
import Twin from './pages/Twin'
import type { Card, Coverage } from './types'
import { apply as applyTheme, choose as chooseTheme, current as currentTheme, followSystem, type Theme } from './theme'
import { ScopeContext, getScope, setScopeGlobal, type Scope } from './scope'

type Tab = 'discover' | 'recall' | 'twin'

export default function App() {
  const [tab, setTab] = useState<Tab>('discover')
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('pata.lang') as Lang) || 'en')
  const [coverage, setCoverage] = useState<Coverage | null>(null)
  const [scope, setScope] = useState<Scope>(getScope())
  const [theme, setTheme] = useState<Theme>(currentTheme())
  useEffect(() => { applyTheme(theme); return followSystem(setTheme) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const toggleTheme = () => { const n: Theme = theme === 'dark' ? 'light' : 'dark'; chooseTheme(n); setTheme(n) }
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
          <svg className="logo" viewBox="0 0 40 40" aria-hidden="true">
            <path d="M20 2.5C12 2.5 5.8 8.7 5.8 16.5 5.8 27 20 37.5 20 37.5S34.2 27 34.2 16.5C34.2 8.7 28 2.5 20 2.5z" fill="#ffd43b" stroke="#1c2026" strokeWidth="2.2" strokeLinejoin="round" />
            <path d="M11 16.5c2.3-3.8 5.4-5.8 9-5.8s6.7 2 9 5.8c-2.3 3.8-5.4 5.8-9 5.8s-6.7-2-9-5.8z" fill="#fff" stroke="#1c2026" strokeWidth="1.8" />
            <circle cx="20" cy="16.5" r="3.6" fill="#1c2026" /><circle cx="21.2" cy="15.3" r="1.1" fill="#fff" />
          </svg>
          <div><h1>Drishti<span className="dev" lang="hi">दृष्टि</span></h1><p>{t('tagline', lang)}</p></div>
        </div>
        <nav aria-label="Main">
          {(['discover', 'recall', 'twin'] as Tab[]).filter(k => k !== 'twin' || twinOn).map(k => (
            <button key={k} className={tab === k ? 'on' : ''} aria-current={tab === k ? 'page' : undefined} onClick={() => setTab(k)}>{t(k, lang)}</button>
          ))}
        </nav>
        <button className="theme-toggle" onClick={toggleTheme} aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'} title={theme === 'dark' ? 'Light mode' : 'Dark mode'}>
          {theme === 'dark'
            ? <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round"><circle cx="12" cy="12" r="4.5" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
            : <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11z" /></svg>}
        </button>
        <div className="lang" role="group" aria-label="Interface language">
          {(['en', 'hi', 'mr'] as Lang[]).map(l => <button key={l} className={lang === l ? 'on' : ''} onClick={() => setLang(l)}>{l === 'en' ? 'EN' : l === 'hi' ? 'हिं' : 'मरा'}</button>)}
          <select className={'more-langs' + (['en', 'hi', 'mr'].includes(lang) ? '' : ' on')} aria-label="More languages" title="More languages (partly translated, not yet reviewed by native speakers)"
            value={['en', 'hi', 'mr'].includes(lang) ? '' : lang} onChange={e => e.target.value && setLang(e.target.value as Lang)}>
            <option value="">+16</option>
            {MORE_LANGS.map(m => <option key={m.code} value={m.code}>{m.name} · {m.english}</option>)}
          </select>
        </div>
      </header>

      {health && (!health.index.loaded || !health.param2.configured) && (
        <div className="state no_reliable_match" role="alert">
          {!health.index.loaded && <>Semantic index not available: {health.index.error}. </>}
          {!health.param2.configured && <>Param 2 API is not configured, so new semantic searches cannot run. Drishti has no fallback model.</>}
        </div>
      )}
      {(!ack || needAck) && (
        <div className={`privacy ${needAck ? 'attention' : ''}`} role="note">
          <p>{t('privacy', lang)}</p>
          <button onClick={() => { setAck(true); setNeedAck(false); sessionStorage.setItem('pata.ack', '1') }}>{t('understood', lang)}</button>
        </div>
      )}
      {(
        <div className="scope-row" role="radiogroup" aria-label={t('scopeLabel', lang)}>
          <span className="small muted">{t('scopeLabel', lang)}:</span>
          <div className="seg">
            <button role="radio" aria-checked={scope === 'mumbai'} className={scope === 'mumbai' ? 'on' : ''} onClick={() => changeScope('mumbai')}>{t('scopeMumbai', lang)}</button>
            <button role="radio" aria-checked={scope === 'all'} className={scope === 'all' ? 'on' : ''} onClick={() => changeScope('all')}>{t('scopeAll', lang)}</button>
          </div>
        </div>
      )}
      {coverage && (
        <p className="coverage-line">{scope === 'mumbai' && coverage.mumbai
          ? t('mumbaiLine', lang).replace('{n}', String(coverage.mumbai.searchable))
          : t('coverageLine', lang).replace('{n}', String(coverage.indexed_vectors)).replace('{states}', coverage.states.filter(s => s.rich > 0).map(s => s.state).join(', '))}</p>
      )}

      <ScopeContext.Provider value={scope}>
      <main>
        <div hidden={tab !== 'discover'}><Discover lang={lang} coverage={coverage} onOpen={setDetail} onSimilar={twinOn ? openSimilar : undefined} gate={gate} /></div>
        <div hidden={tab !== 'recall'}><Recall lang={lang} coverage={coverage} onOpen={setDetail} gate={gate} /></div>
        <div hidden={tab !== 'twin' || !twinOn}><Twin lang={lang} coverage={coverage} onOpen={setDetail} initial={twinRef} /></div>
      </main>
      </ScopeContext.Provider>
      {detail && <PlaceDetail id={detail} lang={lang} onClose={() => setDetail(null)} onSimilar={twinOn ? openSimilar : undefined} />}
      <footer>Drishti · BharatGen Embeddathon 2026 prototype · Data: Wikivoyage, Wikipedia (CC BY-SA), Wikidata (CC0), © OpenStreetMap contributors (ODbL), Wikimedia Commons · Distances are straight-line.</footer>
    </div>
  )
}
