from django.db import connection
from django.http import JsonResponse


class HealthCheckMiddleware:
    """
    Answers GET /api/health/ for the hosting platform.

    It runs before everything else, so the platform's internal checker gets
    an answer even when it calls with a host name that is not in
    ALLOWED_HOSTS. It returns no data: only whether the database is reachable.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/api/health/":
            try:
                connection.ensure_connection()
            except Exception:
                return JsonResponse(
                    {"status": "error", "database": "unreachable"}, status=503
                )
            return JsonResponse({"status": "ok"})
        return self.get_response(request)
