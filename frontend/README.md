# Frontend (placeholder)

This directory is reserved for the frontend app (e.g. Vite + React/Vue).
It intentionally contains no framework code yet; initialize it here when
ready, for example:

```bash
cd frontend
npm create vite@latest . -- --template react-ts
npm install
```

## Talking to the backend

Copy `.env.example` to `.env.local` and set the API base URL:

```bash
cp .env.example .env.local
```

```dotenv
# Local backend
VITE_API_BASE_URL=http://localhost:8000
# Deployed backend
# VITE_API_BASE_URL=https://fastapi-backend.onrender.com
```

In code:

```ts
const API_BASE = import.meta.env.VITE_API_BASE_URL;

export async function listItems() {
  const res = await fetch(`${API_BASE}/api/items`);
  if (!res.ok) throw new Error(`Request failed: ${res.status}`);
  return res.json();
}
```

## Option A: direct connection (recommended once deployed)

Point `VITE_API_BASE_URL` at the deployed FastAPI domain and make sure
that frontend origin is listed in the backend's `ALLOWED_ORIGINS`
environment variable (comma-separated, e.g.
`http://localhost:5173,https://your-frontend.vercel.app`).
Without that, the browser will block responses with a CORS error.

## Option B: Vite dev proxy (local development only)

To avoid CORS entirely while developing locally, proxy `/api` through
the Vite dev server in `vite.config.ts`:

```ts
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
```

With the proxy, frontend code can call relative paths (`fetch("/api/items")`)
and `VITE_API_BASE_URL` can be left empty locally. The proxy does not
exist in a production build, so deployed frontends must use Option A.

## Security note

Everything prefixed with `VITE_` is embedded in the browser bundle and
visible to anyone. Only put public URLs here — never database
passwords, Supabase `service_role` keys, or other secrets.
