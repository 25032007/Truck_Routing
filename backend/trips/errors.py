class TripError(Exception):
    """A problem the user can understand and act on."""

    status = 400


class UpstreamError(TripError):
    """A routing, geocoding or weather provider failed."""

    status = 502
