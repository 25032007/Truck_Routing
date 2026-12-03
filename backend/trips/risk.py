"""Weather risk and route recommendation rules (pure Python, no Django)."""

from dataclasses import dataclass
from enum import IntEnum
from math import isfinite


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


LABELS = ("Low", "Moderate", "High", "Severe", "No Travel")
REASONS = (
    "fewer No Travel miles",
    "fewer Severe miles",
    "fewer High miles",
    "lower average risk",
    "shorter travel time",
)


def wind_risk(mph: float) -> Risk:
    if mph >= 55:
        return Risk.NO_TRAVEL
    if mph >= 45:
        return Risk.SEVERE
    if mph >= 35:
        return Risk.HIGH
    if mph >= 25:
        return Risk.MODERATE
    return Risk.LOW


def _precipitation_risk(rate, moderate, high, severe, limit) -> Risk:
    # A shared boundary (e.g. rain 0.25) takes the higher level.
    # No Travel is strictly above the limit, as written in the rules.
    if rate > limit:
        return Risk.NO_TRAVEL
    if rate >= severe:
        return Risk.SEVERE
    if rate >= high:
        return Risk.HIGH
    if rate >= moderate:
        return Risk.MODERATE
    return Risk.LOW


def rain_risk(in_per_hr: float) -> Risk:
    return _precipitation_risk(in_per_hr, 0.10, 0.25, 0.50, 1.00)


def snow_risk(in_per_hr: float) -> Risk:
    return _precipitation_risk(in_per_hr, 0.5, 1.0, 2.0, 3.0)


def checkpoint_risk(
    wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lb: float
) -> Risk:
    """Worst of wind, rain and snow, then apply the load overrides."""
    inputs = {
        "wind_mph": wind_mph,
        "rain_in_hr": rain_in_hr,
        "snow_in_hr": snow_in_hr,
        "load_lb": load_lb,
    }
    for name, value in inputs.items():
        # Missing weather must never be silently treated as safe.
        if value is None or not isfinite(value) or value < 0:
            raise ValueError(f"{name} must be a non-negative number, got {value!r}")

    risk = max(wind_risk(wind_mph), rain_risk(rain_in_hr), snow_risk(snow_in_hr))

    if 45 <= wind_mph < 55 and load_lb > 30_000:
        return Risk.NO_TRAVEL
    if 35 <= wind_mph < 45 and load_lb > 40_000:
        return max(risk, Risk.SEVERE)
    return risk


@dataclass(frozen=True)
class Checkpoint:
    mile: float
    risk: Risk


@dataclass(frozen=True)
class RouteSummary:
    route_id: str
    total_miles: float
    miles_by_risk: dict[Risk, float]
    average_risk: float
    duration_hours: float

    @property
    def is_travelable(self) -> bool:
        return self.miles_by_risk[Risk.NO_TRAVEL] == 0


def summarize_route(
    route_id: str, checkpoints: list[Checkpoint], duration_hours: float
) -> RouteSummary:
    """Each segment takes the worse risk of its two end checkpoints."""
    if len(checkpoints) < 2:
        raise ValueError("A route needs at least two checkpoints")

    miles = {risk: 0.0 for risk in Risk}
    for start, end in zip(checkpoints, checkpoints[1:]):
        length = end.mile - start.mile
        if length <= 0:
            raise ValueError("Checkpoint miles must be strictly increasing")
        miles[max(start.risk, end.risk)] += length

    total = sum(miles.values())
    average = sum(risk * length for risk, length in miles.items()) / total
    return RouteSummary(route_id, total, miles, average, duration_hours)


def ranking_key(summary: RouteSummary) -> tuple:
    # Rounding stops floating point noise from deciding the winner.
    return (
        round(summary.miles_by_risk[Risk.NO_TRAVEL], 1),
        round(summary.miles_by_risk[Risk.SEVERE], 1),
        round(summary.miles_by_risk[Risk.HIGH], 1),
        round(summary.average_risk, 3),
        summary.duration_hours,
    )


def rank_routes(summaries: list[RouteSummary]) -> list[RouteSummary]:
    """Best route first. Check is_travelable before recommending it."""
    return sorted(summaries, key=ranking_key)


def explain(ranked: list[RouteSummary]) -> str:
    """Say why the first route beat the second one."""
    best = ranked[0]
    if not best.is_travelable:
        return "Every route has No Travel conditions. Try a later departure."
    if len(ranked) == 1:
        return "This is the only route available for the trip."
    for reason, ours, theirs in zip(REASONS, ranking_key(best), ranking_key(ranked[1])):
        if ours != theirs:
            return f"It has {reason} than the next best route."
    return "The top routes are equal on risk and travel time."
