# MemoMind web app

React 18, Vite and Tailwind CSS client for the MemoMind API (`../api`). The mobile app in `../mobile` talks to the same API.

## Run

The API must be running (see the root README), then:

```bash
cp .env.example .env     # VITE_API_URL=http://localhost:8000
npm install
npm run dev              # http://localhost:3000
```

## Build

```bash
npm run build            # static files in dist/
```

`VITE_API_URL` is read at **build time**, not at runtime: set it before building for production.
`VITE_SITE_URL` is used to generate the sitemap and the canonical and social tags of each public page.

## Layout

```
src/
├── components/   pages and panels (Login, Dashboard, TranscriptViewer, LiveAssistant, Legal…)
├── services/     API client
├── utils/        auth, SEO tags, live-assistant helpers
├── seo-routes.json   title, description and text of each public route
└── App.jsx       routes
scripts/          sitemap and per-route static HTML, run after the build
```
