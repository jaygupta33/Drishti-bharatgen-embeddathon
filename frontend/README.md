# Drishti frontend

React 19 + Vite + TypeScript + Leaflet. A single-page app with three tabs (Discover, Recall, Place Twin), served by the
FastAPI backend from `frontend/dist`.

```bash
npm install
npm run build      # → dist/, served by the backend at http://localhost:8765
npm run dev        # hot reload at http://localhost:5173, proxies /api to :8765
```
