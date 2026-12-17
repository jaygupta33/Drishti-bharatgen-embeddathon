export type Image = { file_page: string; thumb_url: string; author: string; license: string; license_url: string | null }
export type Evidence = { kind: string; excerpt: string; url: string; title: string; license: string }
export type Clues = { matched: string[]; contradicted: string[]; unknown: string[] }
export type Card = {
  place_id: string; name: string; category: string; category_label: string; state: string | null
  destination: string | null; lat: number; lon: number; coverage_tier: string
  similarity: number | null; distance_km: number | null; evidence: Evidence | null
  nearby: { feature_type: string; name: string | null; distance_m: number }[]
  image: Image | null; clues: Clues | null; directions_url: string | null
  coord_approx: boolean; coord_source: string
  matched_name?: string; matched_language?: string; indexed?: boolean
}
export type ResultState = { state: 'strong' | 'possible' | 'no_reliable_match' | 'no_results' | 'unclear_input'; message: string; calibrated?: boolean; reason?: string }
export type DetectedLocation = { type: 'state' | 'destination'; name: string; state: string; place_id: string | null; matched: string; certainty: 'stated' | 'uncertain' }
export type SearchResponse = ResultState & {
  results: Card[]; eligible_count: number; indexed_count: number; distance_note?: string | null
  detected_locations?: DetectedLocation[]
  timing_ms?: { embed: number; rank: number }
}
export type Question = { key: string; text: string; text_en: string; candidates_yes: number; candidates_no: number; candidates_unknown: number }
export type RecallResponse = SearchResponse & {
  session_id: string; view: 'global' | 'region'; pool_size: number; remaining: number
  removed_by_strict_clues: number; region: string | null; region_certainty: string | null
  region_indexed_count: number | null; next_questions: Question[]
  input_tokens?: { used: number; limit: number }
}
export type Answer = { key: string; answer: 'yes' | 'no' | 'unknown'; strict: boolean; text: string }
export type Source = { source_id: string; kind: string; url: string; title: string; section: string; license: string; attribution: string; revision: string; retrieved_at: string; excerpt: string }
export type Detail = Card & {
  wikidata_id: string | null; osm_id: string | null; wikivoyage_page: string | null; wikipedia_title: string | null
  elevation_m: number | null; category_method: string; data_completeness: number | null
  sources: Source[]; landmarks: { feature_type: string; name: string | null; osm_ref: string; distance_m: number; method: string }[]
  aliases: { text: string; language: string; kind: string }[]
  attributes: { key: string; question: Record<string, string>; value: boolean | null; method: string | null; evidence: Record<string, unknown> }[]
  images: Image[]; embedded_text: string | null; indexed: boolean
}
export type Filters = {
  origin?: { lat: number; lon: number } | null; origin_place_id?: string | null
  radius_km?: number | null; categories?: string[] | null; states?: string[] | null
  kinds?: string[] | null; bbox?: BBox | null
  scope?: 'mumbai' | 'all'; neighbourhoods?: string[] | null
}
export type BBox = { south: number; west: number; north: number; east: number }
export type Coverage = {
  total_places: number; tiers: Record<string, number>; indexed_vectors: number; index_version: string | null
  states: { state: string; places: number; rich: number }[]; categories: { category: string; label: string; places: number }[]
  sources: { kind: string; license: string; attribution: string; records: number }[]
  places_with_licensed_image: number; places_with_mapped_nearby_features: number; built_at: string | null
  calibration: Record<string, unknown> | null
  mumbai?: { boundary: string; total_places: number; searchable: number; browse_only: number; approximate_coordinates: number
    centre: [number, number]; neighbourhoods: { name: string; searchable: number }[]; categories: { category: string; label: string; searchable: number }[] } | null
}
