from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from .errors import TripError
from .heatmap import build_heatmap
from .planner import plan_trip
from .serializers import HeatmapSerializer, PlanSerializer


def _run(serializer_class, action, request):
    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    try:
        return Response(action(**serializer.validated_data))
    except TripError as exc:
        return Response({"error": str(exc)}, status=exc.status)


@api_view(["POST"])
def plan(request):
    return _run(PlanSerializer, plan_trip, request)


@api_view(["POST"])
def heatmap(request):
    return _run(HeatmapSerializer, build_heatmap, request)


@api_view(["GET"])
@throttle_classes([])
def health(request):
    return Response({"status": "ok"})
