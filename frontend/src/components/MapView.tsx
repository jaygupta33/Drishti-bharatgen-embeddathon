import 'leaflet/dist/leaflet.css'
import L from 'leaflet'
import { useEffect } from 'react'
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from 'react-leaflet'
import type { Card } from '../types'

function Fit({ points, token }: { points: [number, number][]; token: unknown }) {
  const map = useMap()
  useEffect(() => {
    // The map can mount before its panel has its final size; re-measure and
    // re-fit whenever the container resizes, otherwise fitBounds uses a stale size.
    const fit = () => {
      map.invalidateSize()
      if (points.length === 1) map.setView(points[0], 11)
      else if (points.length > 1) map.fitBounds(L.latLngBounds(points), { padding: [30, 30], maxZoom: 12 })
    }
    fit()
    const ro = new ResizeObserver(() => fit())
    ro.observe(map.getContainer())
    return () => ro.disconnect()
  }, [token]) // eslint-disable-line react-hooks/exhaustive-deps
  return null
}

export default function MapView({ cards, selected, onSelect, origin, reference }: {
  cards: Card[]; selected: string | null; onSelect: (id: string) => void
  origin?: { lat: number; lon: number } | null; reference?: Card | null
}) {
  const pts: [number, number][] = cards.map(c => [c.lat, c.lon])
  if (origin) pts.push([origin.lat, origin.lon])
  if (reference) pts.push([reference.lat, reference.lon])
  return (
    <MapContainer center={[21.5, 78.9]} zoom={5} className="map" scrollWheelZoom>
      <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" maxZoom={18}
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors' />
      <Fit points={pts} token={cards} />
      {origin && <CircleMarker center={[origin.lat, origin.lon]} radius={7} pathOptions={{ color: '#1d4ed8', fillOpacity: 0.9 }}><Tooltip>Origin</Tooltip></CircleMarker>}
      {reference && <CircleMarker center={[reference.lat, reference.lon]} radius={9} pathOptions={{ color: '#7c2d12', fillColor: '#c2410c', fillOpacity: 0.9 }}><Tooltip permanent direction="top">{reference.name}</Tooltip></CircleMarker>}
      {cards.map((c, i) => (
        <CircleMarker key={c.place_id} center={[c.lat, c.lon]} radius={selected === c.place_id ? 11 : 8}
          pathOptions={{ color: c.coord_approx ? '#2f5d46' : '#fff', weight: 2, dashArray: c.coord_approx ? '3 3' : undefined, fillColor: selected === c.place_id ? '#c2410c' : '#2f5d46', fillOpacity: c.coord_approx ? 0.25 : 0.95 }}
          eventHandlers={{ click: () => onSelect(c.place_id) }}>
          <Tooltip direction="top">{i + 1}. {c.name}{c.coord_approx ? ' (approximate: town centre)' : ''}</Tooltip>
        </CircleMarker>
      ))}
    </MapContainer>
  )
}
