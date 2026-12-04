"""End-to-end tests with the TomTom and Open-Meteo calls faked."""

from datetime import timedelta
from unittest.mock import call, patch

import requests
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

HOUR = 3600


class FakeResponse:
    def __init__(self, data, status=200):
        self.data, self.status_code = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)


def tomtom_route(bend, travel_mode="truck"):
    """A route from (35, -100) to (35, -97); `bend` moves its middle north."""
    points = [(35, -100), (35 + bend, -99), (35 + bend, -98), (35, -97)]
    return {
        "summary": {"lengthInMeters": 290_000, "travelTimeInSeconds": 3 * HOUR},
        "legs": [{"points": [{"latitude": a, "longitude": b} for a, b in points]}],
        "sections": [{"sectionType": "TRAVEL_MODE", "travelMode": travel_mode}],
        "guidance": {
            "instructions": [
                {"routeOffsetInMeters": 0, "travelTimeInSeconds": 0},
                {"routeOffsetInMeters": 100_000, "travelTimeInSeconds": HOUR},
                {"routeOffsetInMeters": 290_000, "travelTimeInSeconds": 3 * HOUR},
            ]
        },
    }


def fake_get(windy_latitude=None, routes=None):
    routes = routes or [tomtom_route(0), tomtom_route(0.5), tomtom_route(-0.5)]

    def get(url, params=None, timeout=30, **kwargs):
        if "geocode" in url:
            name = url.rsplit("/", 1)[1].removesuffix(".json")
            lng = -100 if name == "Start" else -97
            item = {"address": {"freeformAddress": name}, "position": {"lat": 35, "lon": lng}}
            return FakeResponse({"results": [item]})
        if "calculateRoute" in url:
            # Via point requests find nothing new.
            return FakeResponse({}, 400) if "circle(" in url else FakeResponse({"routes": routes})
        if "weather.gov" in url:
            return FakeResponse({}, 404)
        latitudes = [float(v) for v in params["latitude"].split(",")]
        today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        hours = params["forecast_days"] * 24
        times = [int(today.timestamp()) + i * HOUR for i in range(hours)]
        results = []
        for lat in latitudes:
            wind = 60 if windy_latitude and windy_latitude(lat) else 5
            results.append(
                {
                    "hourly": {
                        "time": times,
                        "wind_speed_10m": [wind] * hours,
                        "rain": [0] * hours,
                        "showers": [0] * hours,
                        "snowfall": [0] * hours,
                    }
                }
            )
        return FakeResponse(results if len(results) > 1 else results[0])

    return get


@override_settings(TOMTOM_API_KEY="test-key")
class ApiTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.departure = (timezone.now() + timedelta(hours=2)).isoformat()

    def plan(self, **changes):
        body = {
            "origin": "Start",
            "destination": "End",
            "departure_time": self.departure,
            "load_weight_lb": 35_000,
            "interval_miles": 25,
            **changes,
        }
        return self.client.post("/api/plan/", body, content_type="application/json")

    def test_plan_returns_three_routes(self):
        with patch("requests.get", fake_get()):
            response = self.plan()
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(len(data["routes"]), 3)
        self.assertIsNotNone(data["recommended_route_id"])
        route = data["routes"][0]
        self.assertEqual(route["checkpoints"][0]["mile"], 0)
        self.assertEqual(
            route["checkpoints"][-1]["mile"], route["distance_miles"]
        )
        self.assertEqual(len(route["segments"]), len(route["checkpoints"]) - 1)
        etas = [c["eta"] for c in route["checkpoints"]]
        self.assertEqual(etas, sorted(etas))

    def test_windy_routes_are_not_recommended(self):
        # A storm covers the northern route only.
        with patch("requests.get", fake_get(windy_latitude=lambda lat: lat > 35.2)):
            data = self.plan().json()
        best, worst = data["routes"][0], data["routes"][-1]
        self.assertEqual(data["recommended_route_id"], best["id"])
        self.assertTrue(best["travelable"])
        self.assertFalse(worst["travelable"])
        middle = len(worst["checkpoints"]) // 2
        self.assertGreater(worst["checkpoints"][middle]["lat"], 35.2)

    def test_no_recommendation_when_everything_is_blocked(self):
        with patch("requests.get", fake_get(windy_latitude=lambda lat: True)):
            data = self.plan().json()
        self.assertIsNone(data["recommended_route_id"])

    def test_routes_a_truck_cannot_drive_are_dropped(self):
        blocked = tomtom_route(0.5, travel_mode="other")
        with patch("requests.get", fake_get(routes=[tomtom_route(0), blocked])):
            data = self.plan().json()
        self.assertEqual(len(data["routes"]), 1)
        self.assertTrue(data["warnings"])

    def test_short_other_section_is_kept_with_warning(self):
        route = tomtom_route(0)
        route["legs"] = [
            {
                "points": [
                    {"latitude": 35, "longitude": -100},
                    {"latitude": 35, "longitude": -99.95},
                    {"latitude": 35, "longitude": -99},
                    {"latitude": 35, "longitude": -98},
                    {"latitude": 35, "longitude": -97},
                ]
            }
        ]
        route["sections"] = [
            {
                "sectionType": "TRAVEL_MODE",
                "travelMode": "other",
                "startPointIndex": 0,
                "endPointIndex": 1,
            },
            {
                "sectionType": "TRAVEL_MODE",
                "travelMode": "truck",
                "startPointIndex": 1,
                "endPointIndex": 4,
            },
        ]
        with patch("requests.get", fake_get(routes=[route, tomtom_route(0.5), tomtom_route(-0.5)])):
            data = self.plan().json()
        self.assertEqual(len(data["routes"]), 3)
        self.assertTrue(any("may not be approved for trucks" in w for w in data["warnings"]))

    def test_mostly_other_route_is_dropped(self):
        route = tomtom_route(0.5)
        route["sections"] = [
            {
                "sectionType": "TRAVEL_MODE",
                "travelMode": "other",
                "startPointIndex": 0,
                "endPointIndex": 2,
            },
            {
                "sectionType": "TRAVEL_MODE",
                "travelMode": "truck",
                "startPointIndex": 2,
                "endPointIndex": 3,
            },
        ]
        with patch("requests.get", fake_get(routes=[tomtom_route(0), route])):
            data = self.plan().json()
        self.assertEqual(len(data["routes"]), 1)

    def test_duplicate_routes_are_removed(self):
        with patch("requests.get", fake_get(routes=[tomtom_route(0), tomtom_route(0)])):
            self.assertEqual(len(self.plan().json()["routes"]), 1)

    def test_invalid_input(self):
        past = (timezone.now() - timedelta(days=1)).isoformat()
        for changes in (
            {"departure_time": past},
            {"departure_time": "2030-01-01T10:00:00"},
            {"departure_time": "2026-13-45T10:00:00Z"},
            {"load_weight_lb": -1},
            {"interval_miles": 7},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(self.plan(**changes).status_code, 400)

    def test_provider_error_does_not_leak_the_key(self):
        with (
            patch("requests.get", lambda *args, **kwargs: FakeResponse({}, 403)),
            patch("time.sleep"),
        ):
            response = self.plan()
        self.assertEqual(response.status_code, 502)
        self.assertIn("403", response.json()["error"])
        self.assertNotIn("test-key", response.content.decode())

    def test_weather_limit_gives_clear_error(self):
        working = fake_get()

        def limited(url, params=None, timeout=30, **kwargs):
            if "open-meteo" in url:
                return FakeResponse({}, status=429)
            return working(url, params, timeout, **kwargs)

        with patch("requests.get", limited), patch("time.sleep") as sleep:
            response = self.plan()
        self.assertEqual(response.status_code, 502)
        self.assertIn("limit", response.json()["error"])
        self.assertEqual(sleep.call_args_list, [call(2), call(4)])

        # Failed requests must not be cached.
        with patch("requests.get", working):
            self.assertEqual(self.plan().status_code, 200)

    def test_weather_retries_on_429_then_succeeds(self):
        working = fake_get()
        weather_calls = 0

        def flaky(url, params=None, timeout=30, **kwargs):
            nonlocal weather_calls
            if "open-meteo" in url:
                weather_calls += 1
                if weather_calls == 1:
                    return FakeResponse({}, status=429)
            return working(url, params, timeout, **kwargs)

        with (
            patch("requests.get", flaky),
            patch("time.sleep") as sleep,
            self.assertLogs("trips.weather", level="WARNING") as logs,
        ):
            response = self.plan()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(weather_calls, 2)
        self.assertEqual(sleep.call_args_list, [call(2)])
        self.assertTrue(any("429" in msg for msg in logs.output))

    def test_weather_429_logs_provider_reason(self):
        working = fake_get()

        def limited(url, params=None, timeout=30, **kwargs):
            if "open-meteo" in url:
                return FakeResponse({"error": True, "reason": "Minutely API request limit exceeded."}, status=429)
            return working(url, params, timeout, **kwargs)

        with (
            patch("requests.get", limited),
            patch("time.sleep"),
            self.assertLogs("trips.weather", level="WARNING") as logs,
        ):
            response = self.plan()
        self.assertEqual(response.status_code, 502)
        self.assertIn("limit", response.json()["error"])
        self.assertTrue(any("Minutely API request limit exceeded." in msg for msg in logs.output))

    def test_weather_falls_back_to_nws_on_429(self):
        working = fake_get()
        start = timezone.now().replace(minute=0, second=0, microsecond=0)
        valid_time = f"{start.isoformat()}/PT12H"

        def with_nws(url, params=None, timeout=30, **kwargs):
            if "open-meteo" in url:
                return FakeResponse({"reason": "Daily API request limit exceeded."}, status=429)
            if "api.weather.gov/points/" in url:
                return FakeResponse(
                    {"properties": {"forecastGridData": "https://api.weather.gov/gridpoints/OUN/1,1"}}
                )
            if "api.weather.gov/gridpoints/" in url:
                return FakeResponse(
                    {
                        "properties": {
                            "windSpeed": {"uom": "wmoUnit:km_h-1", "values": [{"validTime": valid_time, "value": 16.09}]},
                            "quantitativePrecipitation": {"uom": "wmoUnit:mm", "values": [{"validTime": valid_time, "value": 0.0}]},
                            "snowfallAmount": {"uom": "wmoUnit:mm", "values": [{"validTime": valid_time, "value": 0.0}]},
                        }
                    }
                )
            return working(url, params, timeout, **kwargs)

        with patch("requests.get", with_nws), patch("time.sleep"):
            response = self.plan()
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        first_cp = data["routes"][0]["checkpoints"][0]
        self.assertAlmostEqual(first_cp["wind_mph"], 10.0, delta=0.1)
        self.assertIn(
            "Weather comes from the US National Weather Service because the main "
            "forecast service is busy. Values may differ slightly.",
            data["warnings"],
        )

    def test_weather_retries_on_5xx_then_succeeds(self):
        working = fake_get()
        weather_calls = 0

        def flaky(url, params=None, timeout=30, **kwargs):
            nonlocal weather_calls
            if "open-meteo" in url:
                weather_calls += 1
                if weather_calls == 1:
                    return FakeResponse({}, status=503)
            return working(url, params, timeout, **kwargs)

        with patch("requests.get", flaky), patch("time.sleep") as sleep:
            response = self.plan()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(weather_calls, 2)
        self.assertEqual(sleep.call_args_list, [call(2)])

    def test_plan_and_heatmap_share_weather_cache(self):
        working = fake_get()
        requested_cells = []

        def recording(url, params, timeout):
            if "open-meteo" in url:
                lats = [float(v) for v in params["latitude"].split(",")]
                lngs = [float(v) for v in params["longitude"].split(",")]
                requested_cells.append(set(zip(lats, lngs)))
            return working(url, params, timeout)

        with patch("requests.get", recording):
            self.assertEqual(self.plan().status_code, 200)
            body = {
                "routes": [[[-100, 35], [-97, 35]]],
                "departure_time": self.departure,
                "load_weight_lb": 20_000,
            }
            response = self.client.post(
                "/api/heatmap/", body, content_type="application/json"
            )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(requested_cells), 2)
        plan_cells, heatmap_cells = requested_cells
        # Cells already fetched by plan (like endpoints (35.0, -100.0) and (35.0, -97.0)) are reused.
        self.assertIn((35.0, -100.0), plan_cells)
        self.assertIn((35.0, -97.0), plan_cells)
        self.assertTrue(plan_cells.isdisjoint(heatmap_cells))

    def test_long_trip_14_days_ahead_caps_forecast_days(self):
        long_route = tomtom_route(0)
        long_route["summary"] = {
            "lengthInMeters": 2_400_000,
            "travelTimeInSeconds": 24 * HOUR,
        }
        long_route["guidance"]["instructions"][-1] = {
            "routeOffsetInMeters": 2_400_000,
            "travelTimeInSeconds": 24 * HOUR,
        }
        working = fake_get(routes=[long_route])
        seen_days = []

        def recording(url, params, timeout):
            if "open-meteo" in url:
                seen_days.append(params["forecast_days"])
            return working(url, params, timeout)

        far_departure = (timezone.now() + timedelta(days=13, hours=23)).isoformat()
        with patch("requests.get", recording):
            response = self.plan(departure_time=far_departure, interval_miles=50)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(seen_days, [16])

    def test_heatmap(self):
        body = {
            "routes": [[[-100, 35], [-97, 35]]],
            "departure_time": self.departure,
            "load_weight_lb": 20_000,
        }
        with patch("requests.get", fake_get()):
            response = self.client.post(
                "/api/heatmap/", body, content_type="application/json"
            )
        self.assertEqual(response.status_code, 200, response.content)
        features = response.json()["grid"]["features"]
        self.assertTrue(0 < len(features) <= 100)
        self.assertEqual(len(features[0]["properties"]), 49)
        self.assertEqual(features[0]["properties"]["h48"], 0)
