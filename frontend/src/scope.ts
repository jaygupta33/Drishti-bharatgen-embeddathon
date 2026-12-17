import { createContext } from 'react'

// Geographical scope of searches. "mumbai" = the verified Greater Mumbai boundary (applied by the server as an
// eligibility filter before cosine ranking); "all" = every covered region. Stored so reloading keeps the choice.
export type Scope = 'mumbai' | 'all'
let current: Scope = (localStorage.getItem('pata.scope') as Scope) || 'mumbai'
export const getScope = () => current
export const setScopeGlobal = (s: Scope) => { current = s; localStorage.setItem('pata.scope', s) }
export const ScopeContext = createContext<Scope>(current)
export const MUMBAI_CENTRE: [number, number] = [19.076, 72.8777]
