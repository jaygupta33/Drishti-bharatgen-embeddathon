import 'leaflet/dist/leaflet.css'
import L from 'leaflet'
import { useContext, useEffect, useState } from 'react'
import { MUMBAI_CENTRE, ScopeContext } from '../scope'
import { Circle, CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { t, type Lang } from '../i18n'
import type { BBox, Card } from '../types'

// Radius drawn around an approximate (town-centre) position. It is a visual cue that the exact spot is unknown,
// not a claim that the place lies inside it.
const APPROX_RADIUS_M = 4000

function Fit({ points, token }: { points: [number, number][]; token: unknown }) {
  const map = useMap()
  const scope = useContext(ScopeContext)
  useEffect(() => {
    // The map can mount before its panel has its final size; re-measure and
    // re-fit whenever the container resizes, otherwise fitBounds uses a stale size.
    const fit = () => {
      map.invalidateSize()
      if (points.length === 0 && scope === 'mumbai') map.setView(MUMBAI_CENTRE, 11)
      else if (points.length === 0) map.setView([21.5, 78.9], 5)
      else if (points.length === 1) map.setView(points[0], 11)
      else if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [30, 30], maxZoom: 12 })
    }
    fit()
    const ro = new ResizeObserver(() => fit())
    ro.observe(map.getContainer())
    return () => ro.disconnect()
  }, [token, scope]) // eslint-disable-line react-hooks/exhaustive-deps
  return null
}

// Scroll-wheel zoom only after a deliberate click/focus on the map, so scrolling the page never zooms it.
function DeliberateWheel({ onArmed }: { onArmed: (v: boolean) => void }) {
  const map = useMap()
  useEffect(() => {
    const el = map.getContainer()
    const arm = () => { map.scrollWheelZoom.enable(); onArmed(true) }
    const disarm = () => { map.scrollWheelZoom.disable(); onArmed(false) }
    map.on('click', arm)
    el.addEventListener('focus', arm)
    el.addEventListener('mouseleave', disarm)
    el.addEventListener('blur', disarm)
    return () => { map.off('click', arm); el.removeEventListener('focus', arm); el.removeEventListener('mouseleave', disarm); el.removeEventListener('blur', disarm) }
  }, [map, onArmed])
  return null
}

function AreaButton({ lang, onSearchArea }: { lang: Lang; onSearchArea: (b: BBox) => void }) {
  const map = useMap()
  const go = () => {
    const b = map.getBounds()
    onSearchArea({ south: +b.getSouth().toFixed(4), west: +b.getWest().toFixed(4), north: +b.getNorth().toFixed(4), east: +b.getEast().toFixed(4) })
  }
  return (
    <div className="leaflet-top leaflet-right"><div className="leaflet-control">
      <button type="button" className="area-btn" onClick={e => { e.stopPropagation(); go() }}>{t('searchArea', lang)}</button>
    </div></div>
  )
}

export default function MapView({ cards, selected, onSelect, origin, reference, lang = 'en', onSearchArea }: {
  cards: Card[]; selected: string | null; onSelect: (id: string) => void
  origin?: { lat: number; lon: number } | null; reference?: Card | null
  lang?: Lang; onSearchArea?: (b: BBox) => void
}) {
  const [armed, setArmed] = useState(false)
  const pts: [number, number][] = cards.map(c => [c.lat, c.lon])
  if (origin) pts.push([origin.lat, origin.lon])
  if (reference) pts.push([reference.lat, reference.lon])
  return (
    <div className="mapbox">
      <MapContainer center={[21.5, 78.9]} zoom={5} className="map" scrollWheelZoom={false} keyboard>
        <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={18}
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
        <Fit points={pts} token={cards} />
        <DeliberateWheel onArmed={setArmed} />
        {onSearchArea && <AreaButton lang={lang} onSearchArea={onSearchArea} />}
        {origin && <CircleMarker center={[origin.lat, origin.lon]} radius={7} pathOptions={{ color: '#1d4ed8', fillOpacity: 0.9 }}><Tooltip>Origin</Tooltip></CircleMarker>}
        {reference && <CircleMarker center={[reference.lat, reference.lon]} radius={9} pathOptions={{ color: '#7c2d12', fillColor: '#c2410c', fillOpacity: 0.9 }}><Tooltip permanent direction="top">{reference.name}</Tooltip></CircleMarker>}
        {cards.map((c, i) => c.coord_approx ? (
          <Circle key={c.place_id} center={[c.lat, c.lon]} radius={APPROX_RADIUS_M}
            pathOptions={{ color: selected === c.place_id ? '#c2410c' : '#2f5d46', weight: 2, dashArray: '4 4', fillOpacity: 0.12 }}
            eventHandlers={{ click: () => onSelect(c.place_id) }}>
            <Tooltip direction="top">{i + 1}. {c.name} — {t('approxArea', lang).replace('{x}', c.destination ?? '')}</Tooltip>
          </Circle>
        ) : (
          <CircleMarker key={c.place_id} center={[c.lat, c.lon]} radius={selected === c.place_id ? 11 : 8}
            pathOptions={{ color: '#fff', weight: 2, fillColor: selected === c.place_id ? '#c2410c' : '#2f5d46', fillOpacity: 0.95 }}
            eventHandlers={{ click: () => onSelect(c.place_id) }}>
            <Tooltip direction="top">{i + 1}. {c.name}</Tooltip>
          </CircleMarker>
        ))}
      </MapContainer>
      {!armed && <p className="map-hint muted small">{t('wheelHint', lang)}</p>}
    </div>
  )
}
