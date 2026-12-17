# Routewise — weather-aware route planning

Responsive React + Django app for comparing live route alternatives using forecast weather, load weight, and travel time. Geocoding uses OpenStreetMap Nominatim, driving routes use OSRM, and hourly forecasts use Open-Meteo. No API keys are required.

## Run locally

Requires Node 20+ and Python 3.10+.

```sh
npm install
npm run dev
```

In another terminal:

```sh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```

Vite proxies `/api` to Django during local development. The health endpoint is `GET /api/health/`; analyze a trip with `POST /api/routes/analyze/` and JSON fields `origin`, `destination`, `departure_at` (ISO-8601), `load_weight_lb`, and optional `checkpoint_miles` (10, 25, or 50).

## Deploy on Render

1. Push the repository to GitHub.
2. In Render, choose **New → Blueprint**, select this repository, and apply `render.yaml`.
3. Render builds the Vite frontend and serves it with Django. Check `/api/health/` on the generated `onrender.com` URL.

The free Render service sleeps after inactivity, so the first request may be slow. Public routing and forecast providers have rate limits and no uptime guarantee. OSRM uses a standard passenger-car driving profile and does not account for truck height, weight, hazmat, or road restrictions. Verify truck suitability and live road advisories before departure.

## Risk and ranking

Each checkpoint uses its estimated arrival time. Wind, rain, and snow are classified by the project thresholds; load overrides apply for high winds. Route ranking is lexicographic: fewest severe/no-travel miles, fewest high-risk miles, lowest average risk, shortest duration. The slider displays checkpoint conditions from arrival through 48 hours later.

## Project structure

- `src/` — React app and responsive styles
- `backend/` — Django settings, URLs, and WSGI entrypoint
- `routing/` — geocoding, route analysis, forecast sampling, and risk classification
- `render.yaml` — free-tier Render deployment blueprint
