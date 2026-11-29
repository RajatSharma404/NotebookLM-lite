---
name: frontend-vite-pwa
description: >-
  Use this skill when diagnosing or fixing Vite dev server WebSocket/HMR errors,
  PWA Service Worker caching issues, blank white screens, deprecated PWA meta tags,
  or frontend production builds in NotebookLM-lite.
---

# Frontend Vite & PWA Troubleshooting

## Steps
1. **Prevent Service Worker interference in Vite dev mode**:
   - Never register `public/sw.js` during `vite` development (`import.meta.env.DEV`), because precaching `/` or `/index.html` freezes stale HMR `?token=` scripts and causes WebSocket failures or blank screens.
   - Register `/sw.js` from `frontend/src/main.tsx` ONLY when `import.meta.env.PROD` is true.
   - In `import.meta.env.DEV`, proactively unregister any previously installed Service Workers and delete `notebooklm-*` caches so browsers recover cleanly.
2. **Keep `public/sw.js` safe for production**:
   - Skip Vite dev paths (`/@vite/`, `/@react-refresh`, `/src/`, `/node_modules/`), WebSockets, non-GET requests, and `/api/` endpoints.
   - Ensure `fetch` handlers never resolve to `undefined` inside `event.respondWith(...)` (always fall back to network or a valid error `Response`).
   - Bump `CACHE_VERSION` whenever precache or fetch logic changes.
3. **Ensure valid PWA & Error Boundary hygiene**:
   - In `frontend/index.html`, include `<meta name="mobile-web-app-capable" content="yes" />` alongside `<meta name="apple-mobile-web-app-capable" content="yes" />` to eliminate deprecation warnings.
   - Ensure `frontend/vite.config.ts` configures `server` and `hmr` consistently for `127.0.0.1:5173` and `localhost:5173` (and proxies `/api` to `http://127.0.0.1:8000`).
   - Guard the React root with an Error Boundary so runtime/API failures render an actionable error screen rather than a blank white page.
4. **Verify**:
   - Run `npm test -- --run`, `npx tsc --noEmit`, and `npm run build` inside `frontend/`.
   - When verifying in a live browser, check that `#root` renders visible UI and browser console has zero Vite WebSocket or unhandled React errors.
