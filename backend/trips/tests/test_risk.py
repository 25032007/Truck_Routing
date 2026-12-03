import unittest

from trips.risk import (
    Checkpoint,
    Risk,
    checkpoint_risk,
    rain_risk,
    rank_routes,
    snow_risk,
    summarize_route,
    wind_risk,
)

L, M, H, S, N = Risk


class ThresholdTests(unittest.TestCase):
    def check(self, function, cases):
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(function(value), expected)

    def test_wind(self):
        self.check(wind_risk, [(0, L), (24.9, L), (25, M), (34.9, M), (35, H),
                               (44.9, H), (45, S), (54.9, S), (55, N)])

    def test_rain(self):
        self.check(rain_risk, [(0.09, L), (0.10, M), (0.25, H), (0.50, S),
                               (1.00, S), (1.01, N)])

    def test_snow(self):
        self.check(snow_risk, [(0.49, L), (0.5, M), (1.0, H), (2.0, S),
                               (3.0, S), (3.01, N)])


class LoadRuleTests(unittest.TestCase):
    def test_load_rules(self):
        cases = [
            (55, 0, N),
            (45, 30_000, S),
            (45, 30_001, N),
            (35, 40_000, H),
            (35, 40_001, S),
            (34.9, 80_000, M),
        ]
        for wind, load, expected in cases:
            with self.subTest(wind=wind, load=load):
                self.assertEqual(checkpoint_risk(wind, 0, 0, load), expected)

    def test_load_override_never_lowers_risk(self):
        self.assertEqual(checkpoint_risk(40, 1.5, 0, 50_000), N)

    def test_worst_condition_wins(self):
        self.assertEqual(checkpoint_risk(10, 0.6, 0.7, 0), S)

    def test_bad_weather_data_is_rejected(self):
        for bad in (None, float("nan"), -1):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                checkpoint_risk(bad, 0, 0, 0)


def route(route_id, risks, hours):
    points = [Checkpoint(i * 10, risk) for i, risk in enumerate(risks)]
    return summarize_route(route_id, points, hours)


class RecommendationTests(unittest.TestCase):
    def order(self, *routes):
        return [r.route_id for r in rank_routes(list(routes))]

    def test_segment_takes_worse_endpoint(self):
        summary = route("a", [L, S, L], 1)
        self.assertEqual(summary.miles_by_risk[S], 20)
        self.assertEqual(summary.average_risk, 3)

    def test_no_travel_ranks_last(self):
        self.assertEqual(
            self.order(route("blocked", [N, L], 1), route("severe", [S, S], 9)),
            ["severe", "blocked"],
        )

    def test_severe_before_high(self):
        self.assertEqual(
            self.order(route("severe", [S, L], 1), route("high", [H, H, H], 9)),
            ["high", "severe"],
        )

    def test_average_then_time(self):
        self.assertEqual(
            self.order(
                route("moderate", [M, M], 1),
                route("slow", [L, L], 5),
                route("fast", [L, L], 4),
            ),
            ["fast", "slow", "moderate"],
        )

    def test_route_needs_two_checkpoints(self):
        with self.assertRaises(ValueError):
            route("a", [L], 1)


