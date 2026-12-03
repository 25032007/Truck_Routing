"""Small geometry helpers. Points are (lat, lng) tuples."""

from bisect import bisect_left, bisect_right
from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.8


def haversine_miles(a, b) -> float:
    lat1, lng1, lat2, lng2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * asin(sqrt(h))


def cumulative_miles(points) -> list[float]:
    totals = [0.0]
    for a, b in zip(points, points[1:]):
        totals.append(totals[-1] + haversine_miles(a, b))
    return totals


def interpolate(x, xs, ys) -> float:
    """Piecewise linear interpolation; xs must be non-decreasing."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    share = (x - xs[i - 1]) / (xs[i] - xs[i - 1])
    return ys[i - 1] + share * (ys[i] - ys[i - 1])


def point_at_mile(points, miles, mile) -> tuple:
    """Binary search keeps this fast on routes with thousands of points."""
    i = min(max(bisect_right(miles, mile), 1), len(points) - 1)
    span = miles[i] - miles[i - 1]
    share = min(max((mile - miles[i - 1]) / span, 0), 1) if span else 1
    (lat1, lng1), (lat2, lng2) = points[i - 1], points[i]
    return lat1 + share * (lat2 - lat1), lng1 + share * (lng2 - lng1)


def slice_by_miles(points, miles, marks) -> list[list]:
    """Cut a line into the pieces between consecutive mile marks."""
    return [
        [
            point_at_mile(points, miles, start),
            *points[bisect_right(miles, start) : bisect_left(miles, end)],
            point_at_mile(points, miles, end),
        ]
        for start, end in zip(marks, marks[1:])
    ]


def simplify(points, tolerance=0.001) -> list:
    """Douglas-Peucker line simplification (tolerance in degrees)."""
    if len(points) < 3:
        return list(points)
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (y1, x1), (y2, x2) = points[first], points[last]
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy
        worst, worst_index = 0.0, None
        for i in range(first + 1, last):
            y, x = points[i]
            t = 0.0
            if length_sq:
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length_sq))
            distance_sq = (x - x1 - t * dx) ** 2 + (y - y1 - t * dy) ** 2
            if distance_sq > worst:
                worst, worst_index = distance_sq, i
        if worst > tolerance**2:
            keep.add(worst_index)
            stack.append((first, worst_index))
            stack.append((worst_index, last))
    return [points[i] for i in sorted(keep)]
