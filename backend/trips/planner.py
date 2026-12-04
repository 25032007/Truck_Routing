"""Builds route options with weather risk at every checkpoint, then ranks them."""

from datetime import timedelta

from . import tomtom, weather
from .geo import interpolate, point_at_mile, simplify, slice_by_miles
from .risk import LABELS, Checkpoint, checkpoint_risk, explain, rank_routes, summarize_route


def checkpoint_miles(total: float, interval: int) -> list[float]:
    """Every `interval` miles, always including the origin and destination."""
    marks = [float(mile) for mile in range(0, int(total) + 1, interval)]
    if total - marks[-1] > 0.5 or len(marks) == 1:
        marks.append(total)
    else:
        marks[-1] = total
    return marks


def lay_out_stops(route, departure, interval) -> list[tuple]:
    """(mile, point, arrival time) for each checkpoint on a route."""
    stops = []
    for mile in checkpoint_miles(route.total_miles, interval):
        seconds = interpolate(mile, route.anchor_miles, route.anchor_seconds)
        point = point_at_mile(route.points, route.miles, mile)
        stops.append((mile, point, departure + timedelta(seconds=seconds)))
    return stops


def evaluate_route(route_id, route, stops, forecasts, resolution, load_lb):
    checkpoints, rows = [], []
    for mile, point, eta in stops:
        series = forecasts[weather.snap(point, resolution)]
        conditions = weather.conditions_at(series, eta.timestamp())
        risk = checkpoint_risk(load_lb=load_lb, **conditions)
        checkpoints.append(Checkpoint(mile, risk))
        rows.append(
            {
                "mile": round(mile, 1),
                "lat": round(point[0], 5),
                "lng": round(point[1], 5),
                "eta": eta.isoformat(timespec="minutes"),
                "risk": risk,
                **conditions,
            }
        )

    pieces = slice_by_miles(route.points, route.miles, [c.mile for c in checkpoints])
    segments = [
        {
            "risk": max(start.risk, end.risk),
            "coordinates": [[round(lng, 5), round(lat, 5)] for lat, lng in simplify(piece)],
        }
        for start, end, piece in zip(checkpoints, checkpoints[1:], pieces)
    ]
    summary = summarize_route(route_id, checkpoints, route.duration_seconds / 3600)
    return summary, {"checkpoints": rows, "segments": segments}


def describe(rank, summary, details) -> dict:
    return {
        "id": summary.route_id,
        "rank": rank,
        "travelable": summary.is_travelable,
        "distance_miles": round(summary.total_miles, 1),
        "duration_hours": round(summary.duration_hours, 2),
        "arrival": details["checkpoints"][-1]["eta"],
        "average_risk": round(summary.average_risk, 2),
        "miles_by_risk": {
            LABELS[risk]: round(miles, 1) for risk, miles in summary.miles_by_risk.items()
        },
        **details,
    }


def plan_trip(origin, destination, departure_time, load_weight_lb, interval_miles) -> dict:
    start = tomtom.geocode(origin)
    end = tomtom.geocode(destination)
    routes = tomtom.get_route_options(start, end, departure_time, load_weight_lb)

    # Place checkpoints on every route first, so weather is fetched in one pass.
    all_stops = [lay_out_stops(r, departure_time, interval_miles) for r in routes]
    points = [point for stops in all_stops for _, point, _ in stops]
    resolution = weather.pick_resolution(points)
    latest = max(stops[-1][2] for stops in all_stops).timestamp()
    forecasts = weather.get_forecasts(
        [weather.snap(p, resolution) for p in points], latest + 3600
    )

    summaries, details = [], {}
    for number, (route, stops) in enumerate(zip(routes, all_stops), start=1):
        route_id = f"route-{number}"
        summary, details[route_id] = evaluate_route(
            route_id, route, stops, forecasts, resolution, load_weight_lb
        )
        summaries.append(summary)
    ranked = rank_routes(summaries)

    warnings = []
    other_miles = max(r.other_miles for r in routes)
    if other_miles > 0:
        approx = max(1, round(other_miles))
        unit = "mile" if approx == 1 else "miles"
        warnings.append(
            f"About {approx} {unit} of this route may not be approved for trucks. "
            "Check local truck restrictions before you go."
        )
    if len(ranked) < 3:
        warnings.append(f"Only {len(ranked)} different truck route(s) found.")
    if resolution > 0.1:
        warnings.append(
            f"Long trip: weather uses a {resolution} degree grid "
            "to stay within the free API limit."
        )
    if any(s.get("source") == "nws" for s in forecasts.values()):
        warnings.append(
            "Weather comes from the US National Weather Service because the main "
            "forecast service is busy. Values may differ slightly."
        )
    return {
        "origin": start,
        "destination": end,
        "recommended_route_id": ranked[0].route_id if ranked[0].is_travelable else None,
        "recommendation_reason": explain(ranked),
        "warnings": warnings,
        "routes": [
            describe(rank, s, details[s.route_id]) for rank, s in enumerate(ranked, 1)
        ],
    }
