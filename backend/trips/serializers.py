from datetime import timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers


class TripBaseSerializer(serializers.Serializer):
    departure_time = serializers.CharField()
    load_weight_lb = serializers.IntegerField(min_value=0, max_value=80_000)

    def validate_departure_time(self, value):
        try:
            parsed = parse_datetime(value)
        except ValueError:
            parsed = None
        if parsed is None or parsed.tzinfo is None:
            raise serializers.ValidationError(
                "Use ISO 8601 with a timezone, e.g. 2026-11-28T08:00:00-06:00"
            )
        now = timezone.now()
        if parsed < now - timedelta(minutes=30):
            raise serializers.ValidationError("Departure time cannot be in the past")
        if parsed > now + timedelta(days=14):
            raise serializers.ValidationError("Departure must be within 14 days")
        return parsed


class PlanSerializer(TripBaseSerializer):
    origin = serializers.CharField(min_length=2, max_length=200)
    destination = serializers.CharField(min_length=2, max_length=200)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)


class CoordinateField(serializers.ListField):
    """A [longitude, latitude] pair."""

    def to_internal_value(self, data):
        try:
            lng, lat = (float(v) for v in data)
        except (TypeError, ValueError):
            raise serializers.ValidationError("Expected [longitude, latitude]") from None
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            raise serializers.ValidationError("Coordinate out of range")
        return (lat, lng)


class HeatmapSerializer(TripBaseSerializer):
    routes = serializers.ListField(
        child=serializers.ListField(
            child=CoordinateField(), min_length=2, max_length=20_000
        ),
        min_length=1,
        max_length=3,
    )
