# CareerLens frontend

React 19 + TypeScript + Vite + Tailwind CSS v4 + Recharts.

```bash
npm install
cp .env.example .env   # VITE_API_URL points at the FastAPI backend
npm run dev            # http://localhost:5173
npm run lint
npm run build
```

Structure:

- `src/pages` route-level screens
- `src/components` shared UI; `components/dashboard` and `components/analysis` hold feature widgets
- `src/hooks` data fetching, auth and theme hooks
- `src/lib` API client, types, formatting and theme helpers

See the repository root `README.md` for the full project overview.
