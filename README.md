# Routewise — Weather-aware truck routing

Routewise is a React + Django truck-route planning project. It compares route distance, travel time, weather checkpoints, and load-aware risk rules. This repository includes free-tier deployment manifests for Vercel (frontend) and Render (API).

## Local development

Frontend:

```bash
npm install
npm run dev
```

API:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py runserver
```

Health check: `http://127.0.0.1:8000/api/health/`

## Deployment architecture

- Vercel builds the Vite frontend from the repository root.
- Render runs Django with Gunicorn from the repository root.
- GitHub Pages can publish the frontend demo automatically through `.github/workflows/deploy-pages.yml`.
- `render.yaml` defines the free Render web service and health check.
- `vercel.json` defines the Vite build output and proxies `/api/*` to the Render API using `VITE_API_BASE_URL`.

## Deploy the API to Render

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and select this repository.
3. Render detects `render.yaml` and creates `routewise-api` on the free plan.
4. Open `/api/health/` on the Render URL and confirm it returns HTTP 200.
5. Copy the API origin, for example `https://routewise-api.onrender.com`.

The manifest sets `DEBUG=False`, generates `SECRET_KEY`, and configures the Render hostname. If Render assigns a different hostname, update `ALLOWED_HOSTS` in the Render service environment before redeploying. Free services may sleep after inactivity; the first request can be slow.

## Deploy the frontend to Vercel

1. In Vercel, choose **Add New → Project** and import this GitHub repository.
2. Keep the framework as **Vite** and the root directory as the repository root.
3. Add this environment variable before deploying:

   ```text
   VITE_API_BASE_URL=https://routewise-api.onrender.com
   ```

4. Deploy with the repository's `vercel.json` settings.
5. Open the Vercel URL and verify the dashboard loads.

`VITE_` variables are exposed to browser code. Put only the public API origin there—never provider secrets or private tokens. Redeploy after changing a Vercel environment variable.

## GitHub Pages demo

After the repository is pushed, open **Settings → Pages**, choose **GitHub Actions** as the source, and run the **Deploy frontend to GitHub Pages** workflow under the Actions tab. The demo will be available at `https://<github-user>.github.io/routewise-weather-routing/`. It uses the built-in demo routes unless a backend origin is configured for the build.

## Free provider notes

The API can use public Nominatim, OSRM, and Open-Meteo endpoints as implemented in the backend. Respect each provider's usage policy and add a proper application User-Agent where required. Public free endpoints are not an uptime guarantee, so test provider failures before a live demo.

## Submission checklist

- [ ] GitHub repository is public and contains `src/`, `backend/`, `routing/`, `render.yaml`, `vercel.json`, `package.json`, and `requirements.txt`.
- [ ] Render `/api/health/` returns HTTP 200.
- [ ] Vercel deployment opens successfully.
- [ ] Vercel has `VITE_API_BASE_URL` set to the Render origin and was redeployed afterward.
- [ ] Test the route form with a normal load and a load above 40,000 lb.
- [ ] Confirm browser requests reach the Render API and inspect failures in the Network panel.
- [ ] Record a 5–10 minute walkthrough covering inputs, routes, checkpoint risks, recommendation, and forecast control.
- [ ] Submit the GitHub URL, Vercel URL, Render API URL, and Loom URL.

## Scope note

The dashboard includes a deterministic demo state for offline use and calls the Django API when the form is submitted. The API uses public Nominatim, OSRM, and Open-Meteo services; provider outages return a clearly labelled demo fallback. A deployed URL still requires connecting the repository to your own Render and Vercel accounts.
