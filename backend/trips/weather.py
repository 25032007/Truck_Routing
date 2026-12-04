"""Hourly forecasts from Open-Meteo, fetched in batches and cached by grid cell."""

import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from math import ceil

import requests
from django.core.cache import cache

from .errors import TripError, UpstreamError

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
METNO_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
METNO_HEADERS = {"User-Agent": "TruckRouting/1.0"}
MAX_FORECAST_DAYS = 16
BATCH_SIZE = 100
RETRY_DELAYS = (2, 4)
FIELDS = ("wind_speed_10m", "rain", "showers", "snowfall")


def snap(point, resolution) -> tuple:
    return tuple(round(round(v / resolution) * resolution, 4) for v in point)


def pick_resolution(points, max_cells=400, choices=(0.1, 0.25, 0.5, 1.0)) -> float:
    """Finest grid that stays inside the free tier's per-minute limit."""
    for resolution in choices:
        if len({snap(p, resolution) for p in points}) <= max_cells:
            return resolution
    return choices[-1]


def _forecast_days(until: float) -> int:
    now = datetime.now(timezone.utc)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    return max(1, min(MAX_FORECAST_DAYS, int((until - midnight) // 86400) + 4))


def _rate_limit_reason(response) -> str:
    try:
        body = response.json()
    except ValueError:
        return "unknown"
    return body.get("reason", "unknown") if isinstance(body, dict) else "unknown"


def _fetch_metno_cell(cell) -> dict:
    lat, lng = cell
    resp = requests.get(
        METNO_URL,
        params={"lat": round(lat, 4), "lon": round(lng, 4)},
        headers=METNO_HEADERS,
        timeout=15,
    )
    resp.raise_for_status()
    series = resp.json()["properties"]["timeseries"]
    if not series:
        raise UpstreamError("MET Norway returned no forecast data")

    wind_map, rain_map, snow_map = {}, {}, {}
    for entry in series:
        ts = int(datetime.fromisoformat(entry["time"].replace("Z", "+00:00")).timestamp())
        ts -= ts % 3600
        data = entry["data"]
        instant = data.get("instant", {}).get("details", {})
        if "wind_speed" in instant:
            wind_map[ts] = float(instant["wind_speed"]) * 2.23694
        temp_c = instant.get("air_temperature", 10.0)

        for key, span in (("next_1_hours", 1), ("next_6_hours", 6)):
            block = data.get(key)
            if block and "precipitation_amount" in block.get("details", {}):
                rate = float(block["details"]["precipitation_amount"]) * 0.0393701 / span
                target = snow_map if temp_c <= 0 else rain_map
                for h in range(1, span + 1):
                    target.setdefault(ts + h * 3600, rate)
                break

    if not wind_map:
        raise UpstreamError("MET Norway returned no wind data")
    times = list(range(min(wind_map), max(wind_map) + 1, 3600))
    wind, last_wind = [], 0.0
    for ts in times:
        if ts in wind_map:
            last_wind = wind_map[ts]
        wind.append(round(last_wind, 2))
    return {
        "time": times,
        "wind_speed_10m": wind,
        "rain": [round(rain_map.get(ts, 0.0), 4) for ts in times],
        "showers": [0.0] * len(times),
        "snowfall": [round(snow_map.get(ts, 0.0), 4) for ts in times],
        "source": "fallback",
    }


def _fallback_forecasts(cells) -> list:
    try:
        with ThreadPoolExecutor(max_workers=min(12, max(1, len(cells)))) as pool:
            return list(pool.map(_fetch_metno_cell, cells))
    except (requests.RequestException, ValueError, KeyError, TypeError, UpstreamError):
        raise UpstreamError("Weather fallback failed") from None


def _request(cells, days) -> list:
    params = {
        "latitude": ",".join(str(lat) for lat, _ in cells),
        "longitude": ",".join(str(lng) for _, lng in cells),
        "hourly": ",".join(FIELDS),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timeformat": "unixtime",
        "forecast_days": min(days, MAX_FORECAST_DAYS),
    }
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            response = requests.get(FORECAST_URL, params=params, timeout=30)
            if response.status_code == 429:
                logger.warning("Open-Meteo rate limit (429): %s", _rate_limit_reason(response))
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < len(RETRY_DELAYS):
                    time.sleep(RETRY_DELAYS[attempt])
                    continue
                if response.status_code == 429:
                    try:
                        return _fallback_forecasts(cells)
                    except UpstreamError:
                        raise UpstreamError(
                            "Weather request limit reached. Try again in a minute"
                        ) from None
            response.raise_for_status()
            data = response.json()
            break
        except (requests.RequestException, ValueError):
            raise UpstreamError("Could not load the weather forecast") from None
    results = data if isinstance(data, list) else [data]
    if len(results) != len(cells):
        raise UpstreamError("The weather provider returned incomplete data")
    return [item["hourly"] for item in results]


def get_forecasts(cells, until: float) -> dict:
    """Map each (lat, lng) cell to its hourly series, covering time `until`."""
    keys = {cell: f"wx:{cell[0]}:{cell[1]}" for cell in set(cells)}
    cached = cache.get_many(keys.values())
    found = {
        cell: cached[key]
        for cell, key in keys.items()
        if key in cached and cached[key]["time"][-1] >= until
    }
    missing = sorted(set(keys) - set(found))
    days = _forecast_days(until)
    for start in range(0, len(missing), BATCH_SIZE):
        batch = missing[start : start + BATCH_SIZE]
        fresh = dict(zip(batch, _request(batch, days)))
        cache.set_many({keys[c]: s for c, s in fresh.items()}, 30 * 60)
        found.update(fresh)
    return found


def conditions_at(series: dict, timestamp: float) -> dict:
    """Wind is instantaneous (nearest hour). Rain and snow are totals for the
    preceding hour, so use the hour that ends at or after the timestamp."""
    first = series["time"][0]
    wind_index = int((timestamp - first) / 3600 + 0.5)
    rate_index = ceil((timestamp - first) / 3600)
    try:
        if wind_index < 0 or rate_index < 0:
            raise IndexError
        wind = series["wind_speed_10m"][wind_index]
        rain = series["rain"][rate_index]
        showers = series["showers"][rate_index]
        snow = series["snowfall"][rate_index]
    except IndexError:
        raise TripError("The trip goes beyond the available forecast") from None
    if None in (wind, rain, showers, snow):
        raise TripError("Weather data is unavailable for part of this trip")
    return {
        "wind_mph": wind,
        "rain_in_hr": round(rain + showers, 3),
        "snow_in_hr": snow,
    }
