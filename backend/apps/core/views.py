from rest_framework import status
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from .health import check_database


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request: Request) -> Response:
    """GET /api/health/ - application and database status.

    200 when everything is healthy, 503 when the database is unavailable.
    """
    database_ok = check_database()
    body = {
        "status": "ok" if database_ok else "error",
        "application": "ok",
        "database": "ok" if database_ok else "unavailable",
    }
    response = Response(
        body,
        status=status.HTTP_200_OK if database_ok else status.HTTP_503_SERVICE_UNAVAILABLE,
    )
    response["Cache-Control"] = "no-store"
    return response
