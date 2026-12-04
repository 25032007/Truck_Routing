# Weather-Aware Truck Routing

Helps a truck driver pick the safest route based on weather, load weight and travel time.

## Live demo

- Live app: `<FRONTEND_URL>`
- API: `<BACKEND_URL>/api/health/`

## Try it

Try a load of `80000` lb on a long trip (for example, `Los Angeles, CA` to `New York, NY`) to see how load rules and weather change the risk. Results depend on the live forecast.

## Screenshots

![Route comparison](./docs/screenshots/route-comparison.png)

![Corridor weather heatmap](./docs/screenshots/heatmap.png)

![Mobile layout](./docs/screenshots/mobile.png)

## Features

- Up to 3 truck routes between any origin and destination
- Weather sampled every 10, 25 or 50 miles at the truck's estimated arrival time
- Risk level for every checkpoint, with load weight rules
- Recommended route, or advice to delay when no route is travelable
- Routes, checkpoints, ETAs and summaries on a map
- Corridor weather heatmap with a 0 to 48 hour slider

## Tech stack

| Part | Tools |
|---|---|
| Frontend | React, Vite, MapLibre GL JS, plain CSS |
| Backend | Django, Django REST Framework |
| Data | TomTom (geocoding, truck routing), Open-Meteo (weather), OpenFreeMap (base map) |

## Run locally

With Docker (single command):

```bash
cp backend/.env.example backend/.env   # Windows: copy backend\.env.example backend\.env
# add your TOMTOM_API_KEY to backend/.env
docker compose up --build
```

Open http://localhost:5173.

Or run backend and frontend directly (requires Python 3.10+, Node 20.19+ or 22.12+, and a [TomTom API key](https://developer.tomtom.com/)):

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
# add your TOMTOM_API_KEY to .env
python manage.py runserver
```

Frontend, in a second terminal:

```bash
cd frontend
npm install
cp .env.example .env             # Windows: copy .env.example .env
npm run dev
```

Open http://localhost:5173.

Tests (TomTom and Open-Meteo are faked, so no key or internet is needed):

```bash
cd backend
python manage.py test trips
```

## How it works

1. The backend geocodes both places and asks TomTom for truck routes. If fewer than 3 distinct routes come back, it tries via points on either side of the first route.
2. Checkpoints are placed along each route and given an ETA from TomTom's travel times.
3. Forecasts for all checkpoints are fetched in batches and cached.
4. Each checkpoint gets a risk level, each segment the worse of its two ends, and the routes are ranked.
5. The heatmap loads all 49 hours at once, so moving the slider only restyles the map and makes no requests.

```
backend/trips/
  risk.py      risk rules and ranking
  tomtom.py    geocoding and truck routes
  weather.py   forecasts and caching
  planner.py   puts a trip plan together
  heatmap.py   corridor grid
  geo.py       distance and line helpers
frontend/src/
  App.jsx      page layout and selection
  useTrip.js   API calls and loading states
  components/  form, route cards, checkpoints, map, slider
```

## API

| Method | Path | Body |
|---|---|---|
| GET | `/api/health/` | none |
| POST | `/api/plan/` | `origin`, `destination`, `departure_time` (ISO 8601 with timezone), `load_weight_lb`, `interval_miles` (10, 25 or 50) |
| POST | `/api/heatmap/` | `routes` (lists of `[lng, lat]`), `departure_time`, `load_weight_lb` |

## Assumptions

- A shared threshold boundary (for example rain 0.25 in/hr) takes the higher level. No Travel for rain and snow is strictly above 1.00 and 3.0 in/hr.
- Checkpoint risk is the worst of wind, rain, snow and the load rules.
- Wind is the sustained 10 m wind (not gusts) at the hour nearest the ETA. Rain (including showers) and snow are the totals for the hour containing the ETA.
- Average risk is weighted by distance, from Low = 0 to No Travel = 4.
- Ranking: fewest No Travel, Severe and High miles, then average risk, then travel time. A route with No Travel miles is never recommended.
- ETAs use TomTom truck travel times and do not include driver rest breaks.
- Truck gross weight is the load plus a 35,000 lb empty tractor-trailer. It is 13 ft 6 in high, 22 m long, with 5 axles.
- The heatmap covers 0 to 48 hours after departure. Times are shown in the browser's timezone.

## Limitations

- Open-Meteo's free tier is for non-commercial use and is rate limited. Long trips use a coarser weather grid, and shared hosting IPs can reach limits sooner.
- The app uses Open-Meteo by default and falls back to MET Norway (`api.met.no`) globally when Open-Meteo is rate-limited.
- The MET Norway fallback works worldwide (for up to ~9 days) and is slower than Open-Meteo.
- Caching is in memory, per server process.

## Deploy

**Backend on Render** (web service)

| Setting | Value |
|---|---|
| Root directory | `backend` |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn config.wsgi:application --timeout 120` |
| Environment | `TOMTOM_API_KEY`, `SECRET_KEY`, `CORS_ALLOWED_ORIGINS` (your Vercel URL, no trailing slash) |

**Frontend on Vercel**

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Environment | `VITE_API_URL` (your Render URL, no trailing slash) |
