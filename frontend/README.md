# Pata frontend

React 19 + Vite + TypeScript + Leaflet. A single-page app with four tabs (Discover, Recall, Place Twin, About), served by the
FastAPI backend from `frontend/dist`.

```bash
npm install
npm run build        # → dist/, served by the backend at http://localhost:8765
npm run dev          # hot reload at http://localhost:5173, proxies /api to :8765
```

- **No secrets and no model calls in the browser.** All Param 2 calls happen on the server (`backend/app/services/param2.py`).
  `backend/tests/test_final.py::test_no_credentials_in_repo_or_bundle` checks the built bundle.
- UI strings in English, Hindi and Marathi are hand-written in `src/i18n.ts`. There is no runtime translation.
- `src/components/FilterBar.tsx`: confirmed filters (origin from GPS or a known place, straight-line radius, type, **Kind**, state,
  map area). `MapView.tsx`: wheel zoom only after a click or focus, dashed uncertainty circles for approximate places, a
  "Search this map area" button. `Results.tsx`: detected-location suggestions that apply only after the user clicks Yes.
- Map tiles come from tile.openstreetmap.org and photos from upload.wikimedia.org. Those servers see the user's IP, and the
  privacy notice says so.
