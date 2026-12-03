"""Hourly risk for grid cells covering the corridor around the routes."""

from .errors import TripError
from .geo import cumulative_miles, point_at_mile
from .risk import checkpoint_risk
from .weather import conditions_at, get_forecasts

HOURS = 48
MAX_CELLS = 150
CELL_SIZES = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0)


def corridor_cells(routes) -> tuple[float, list]:
    """Pick the finest cell size that covers the corridor within MAX_CELLS.
    Cells are integer (row, column) pairs."""
    lines = [(points, cumulative_miles(points)) for points in routes]
    for size in CELL_SIZES:
        step = size * 20  # miles between samples, under a third of a cell
        cells = set()
        for points, miles in lines:
            count = int(miles[-1] / step) + 1
            for i in range(count + 1):
                lat, lng = point_at_mile(points, miles, min(i * step, miles[-1]))
                row, column = round(lat / size), round(lng / size)
                cells.update(
                    (row + dr, column + dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1)
                )
            if len(cells) > MAX_CELLS:
                break
        if len(cells) <= MAX_CELLS:
            return size, sorted(cells)
    raise TripError("This corridor is too large for the heatmap")


def build_heatmap(routes, departure_time, load_weight_lb) -> dict:
    """routes: lists of (lat, lng). Returns GeoJSON with properties h0..h48."""
    size, cells = corridor_cells(routes)
    start = departure_time.timestamp()
    centres = {cell: (round(cell[0] * size, 4), round(cell[1] * size, 4)) for cell in cells}
    forecasts = get_forecasts(list(centres.values()), start + (HOURS + 1) * 3600)

    features = []
    half = size / 2
    for cell in cells:
        lat, lng = centres[cell]
        hourly = {}
        for hour in range(HOURS + 1):
            try:
                conditions = conditions_at(forecasts[(lat, lng)], start + hour * 3600)
                level = int(checkpoint_risk(load_lb=load_weight_lb, **conditions))
            except TripError:
                level = -1  # no forecast: show as "no data", never as safe
            hourly[f"h{hour}"] = level
        west, east = lng - half, lng + half
        south, north = lat - half, lat + half
        ring = [[west, south], [east, south], [east, north], [west, north], [west, south]]
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [ring]},
                "properties": hourly,
            }
        )
    return {
        "start_time": departure_time.isoformat(),
        "hours": HOURS,
        "cell_degrees": size,
        "grid": {"type": "FeatureCollection", "features": features},
    }
