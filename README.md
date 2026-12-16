# Routewise — Weather-aware truck routing

A responsive React prototype for comparing three truck routes by weather risk, load weight, and travel time. It is intentionally runnable as a front-end demo with deterministic sample data while the Django integration is added.

## Run the prototype

```bash
npm install
npm run dev
```

This workspace does not include Node/npm, so install Node 20+ locally before running the commands above.

## Run the Django API

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```

The API is available at `POST /api/routes/analyze/` and `GET /api/health/`. The endpoint currently uses deterministic route fixtures so the full app can be demonstrated without paid API keys; replace the fixture block in `routing/views.py` with Mapbox/Google routing and NOAA/Open-Meteo weather calls for production.

## Production implementation direction

1. Add a Django project with a `POST /api/routes/analyze/` endpoint. Accept `origin`, `destination`, `departure_at` (ISO-8601), and `load_weight_lb`.
2. Geocode both addresses with Mapbox Search or Google Geocoding. Keep provider keys server-side in environment variables.
3. Request three alternatives from a routing provider (Mapbox Directions with `alternatives=true` is a good fit). Normalize each response to `distance_miles`, `duration_minutes`, and an encoded/polyline geometry.
4. Create checkpoints at 10, 25, and 50 mile intervals (use the selected interval in the request; default to 25). Interpolate each checkpoint along the route geometry and calculate `eta = departure_at + elapsed_route_time` at that point.
5. Batch weather requests by checkpoint/ETA through NOAA/NWS or a commercial hourly forecast provider. Cache identical coordinate/time windows for 5–10 minutes to keep the slider fast. Return hourly values for 0–48 hours so the UI can scrub locally.
6. Put risk classification in a pure Python module with unit tests. Classify the maximum of wind/rain/snow severity, then apply load overrides: wind ≥55 mph → `no_travel`; wind 45–54 + load >30,000 lb → `no_travel`; wind 35–44 + load >40,000 lb → `severe`.
7. Aggregate each route by severe miles, high miles, average numeric risk, then travel time. Sort exactly in that order and mark the first route as recommended. Do not let a lower ETA outrank a route with more severe miles.
8. Return route summaries, checkpoint risk/ETA/weather, hourly heatmap points, and the provider timestamps. Replace the deterministic `routes` array in `src/main.jsx` with the API response and send form state to the endpoint.

## Suggested API response shape

```json
{
  "recommended_route_id": "a",
  "routes": [{
    "id": "a",
    "name": "Route A",
    "distance_miles": 1022,
    "duration_minutes": 942,
    "arrival_at": "2026-01-18T10:42:00Z",
    "geometry": "encoded-polyline",
    "summary": {"severe_miles": 0, "high_miles": 18, "moderate_miles": 104, "average_risk": 1.4},
    "checkpoints": [{"mile": 25, "lat": 39.1, "lng": -105.2, "eta": "...", "risk": "low", "wind_mph": 18, "rain_in_hr": 0, "snow_in_hr": 0}],
    "forecast": [{"hour": 0, "lat": 39.1, "lng": -105.2, "risk": 1}]
  }]
}
```

## Before submitting

- Add Django tests for every threshold boundary (`24.9/25/35/45/55 mph`, rain/snow boundaries, and both load overrides).
- Add one integration test proving route sorting order: severe miles → high miles → average risk → duration.
- Add loading, empty, invalid-address, provider-timeout, and weather-unavailable states in React.
- Set `VITE_API_BASE_URL` for the deployed front end and configure CORS only for the deployed origin.
- Deploy Django on Render/Fly/ Railway and React on Vercel/Netlify; add API keys as secrets, never to the repo.
