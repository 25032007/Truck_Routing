"""TomTom geocoding and truck routing."""

import time
from dataclasses import dataclass
from hashlib import sha256
from urllib.parse import quote

import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from .errors import TripError, UpstreamError
from .geo import cumulative_miles, haversine_miles, point_at_mile

BASE_URL = "https://api.tomtom.com"
METERS_PER_MILE = 1609.344
KG_PER_LB = 0.45359237
VIA_RADIUS_METERS = 20_000


@dataclass
class Route:
    points: list  # [(lat, lng)]
    miles: list  # distance from the origin at each point
    anchor_miles: list  # with anchor_seconds, used to estimate ETAs
    anchor_seconds: list
    other_miles: float = 0.0

    @property
    def total_miles(self) -> float:
        return self.miles[-1]

    @property
    def duration_seconds(self) -> float:
        return self.anchor_seconds[-1]


def _get(path, params) -> dict:
    if not settings.TOMTOM_API_KEY:
        raise UpstreamError("TOMTOM_API_KEY is not configured on the server")
    params = {**params, "key": settings.TOMTOM_API_KEY}
    try:
        response = requests.get(BASE_URL + path, params=params, timeout=30)
        if response.status_code in (403, 429):
            time.sleep(1)  # the free plan limits requests per second, so retry once
            response = requests.get(BASE_URL + path, params=params, timeout=30)
        if response.status_code == 400:
            raise TripError("No truck route could be calculated for this trip")
        response.raise_for_status()
        return response.json()
    except requests.HTTPError as exc:
        # Never include the exception text: it contains the API key.
        code = exc.response.status_code
        raise UpstreamError(f"The map provider returned an error ({code})") from None
    except (requests.RequestException, ValueError):
        raise UpstreamError("Could not reach the map provider") from None


def geocode(query: str) -> dict:
    key = "geo:" + sha256(query.strip().lower().encode()).hexdigest()
    cached = cache.get(key)
    if cached:
        return cached
    text = quote(query.replace("/", " "), safe="")
    results = _get(f"/search/2/geocode/{text}.json", {"limit": 1}).get("results")
    if not results:
        raise TripError(f"Could not find the location '{query}'")
    position = results[0]["position"]
    place = {
        "label": results[0].get("address", {}).get("freeformAddress", query),
        "lat": position["lat"],
        "lng": position["lon"],
    }
    cache.set(key, place, 24 * 3600)
    return place


def parse_route(data: dict) -> Route | None:
    """Convert a TomTom route. Returns None if too much of it is off truck roads."""
    points = [
        (p["latitude"], p["longitude"]) for leg in data["legs"] for p in leg["points"]
    ]
    miles = cumulative_miles(points)
    if miles[-1] <= 0:
        return None
    total_miles = data["summary"]["lengthInMeters"] / METERS_PER_MILE
    total_seconds = data["summary"]["travelTimeInSeconds"]
    # Match the total to the provider's road distance.
    scale = total_miles / miles[-1]
    miles = [m * scale for m in miles]

    # TomTom marks stretches the requested vehicle cannot drive as "other".
    # Reject only when those stretches are a large part of the trip.
    other_miles = 0.0
    last_idx = len(points) - 1
    for section in data.get("sections", []):
        if section.get("travelMode") == "other":
            start = max(0, section.get("startPointIndex", 0))
            end = min(last_idx, section.get("endPointIndex", last_idx))
            if end > start:
                other_miles += miles[end] - miles[start]
    if other_miles > max(15, 0.05 * total_miles):
        return None

    # Each driving instruction says how long it takes to get there.
    anchors = [(0, 0)]
    for step in data.get("guidance", {}).get("instructions", []):
        mile = step["routeOffsetInMeters"] / METERS_PER_MILE
        seconds = step["travelTimeInSeconds"]
        last_mile, last_seconds = anchors[-1]
        if last_mile < mile < total_miles and last_seconds <= seconds <= total_seconds:
            anchors.append((mile, seconds))
    anchors.append((total_miles, total_seconds))
    anchor_miles, anchor_seconds = map(list, zip(*anchors))
    return Route(points, miles, anchor_miles, anchor_seconds, other_miles)


def request_routes(origin, destination, departure, load_lb, alternatives=0, via=None):
    stops = [f"{origin['lat']},{origin['lng']}", f"{destination['lat']},{destination['lng']}"]
    if via:
        # A circle waypoint steers the route nearby without adding a stop.
        stops.insert(1, f"circle({via[0]:.5f},{via[1]:.5f},{VIA_RADIUS_METERS})")
    is_future = departure > timezone.now()
    params = {
        "travelMode": "truck",
        "vehicleCommercial": "true",
        "departAt": departure.isoformat(timespec="seconds") if is_future else "now",
        "maxAlternatives": alternatives,
        "instructionsType": "coded",
        "vehicleWeight": round((load_lb + settings.TRUCK_EMPTY_WEIGHT_LB) * KG_PER_LB),
        "vehicleHeight": 4.11,  # metres, 13 ft 6 in
        "vehicleWidth": 2.59,
        "vehicleLength": 22,
        "vehicleNumberOfAxles": 5,
    }
    data = _get(f"/routing/1/calculateRoute/{':'.join(stops)}/json", params)
    parsed = (parse_route(route) for route in data.get("routes", []))
    return [route for route in parsed if route]


def _samples(route: Route, count: int):
    return [
        point_at_mile(route.points, route.miles, route.total_miles * i / (count - 1))
        for i in range(count)
    ]


def is_duplicate(candidate: Route, existing: Route) -> bool:
    """True when at least 90% of the candidate runs within 2 miles of the other."""
    reference = _samples(existing, max(2, int(existing.total_miles) + 1))
    checks = _samples(candidate, 40)
    near = sum(
        any(
            abs(p[0] - q[0]) < 0.05 and haversine_miles(p, q) <= 2 for q in reference
        )
        for p in checks
    )
    return near >= 0.9 * len(checks)


def via_candidates(route: Route):
    """Points to the left and right of the route's middle, to force new options."""
    start, end = route.points[0], route.points[-1]
    middle = point_at_mile(route.points, route.miles, route.total_miles / 2)
    d_lat, d_lng = end[0] - start[0], end[1] - start[1]
    for share in (0.12, -0.12, 0.25, -0.25):
        yield (middle[0] - d_lng * share, middle[1] + d_lat * share)


def get_route_options(origin, destination, departure, load_lb, wanted=3) -> list:
    key = (
        f"routes:{origin['lat']},{origin['lng']}:{destination['lat']},"
        f"{destination['lng']}:{departure.timestamp():.0f}:{load_lb}"
    )
    cached = cache.get(key)
    if cached:
        return cached

    routes = []

    def add(candidates):
        for route in candidates:
            if len(routes) >= wanted:
                return
            too_long = routes and route.total_miles > 1.5 * routes[0].total_miles
            if not too_long and not any(is_duplicate(route, r) for r in routes):
                routes.append(route)

    add(request_routes(origin, destination, departure, load_lb, alternatives=wanted - 1))
    if not routes:
        raise TripError("No legal truck route was found for this trip and load")

    for via in via_candidates(routes[0]):
        if len(routes) >= wanted:
            break
        try:
            add(request_routes(origin, destination, departure, load_lb, via=via))
        except TripError:
            continue  # an unreachable via point is not fatal

    cache.set(key, routes, 15 * 60)
    return routes
