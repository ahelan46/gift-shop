import logging
import re
from django.http import HttpResponse, JsonResponse

logger = logging.getLogger(__name__)


_LOCAL_ORIGIN_RE = re.compile(
    r'^https?://(localhost|127\.0\.0\.1)(:\d+)?$',
    re.IGNORECASE,
)
_VERCEL_ORIGIN_RE = re.compile(
    r'^https://[a-z0-9-]+\.vercel\.app$',
    re.IGNORECASE,
)


def _is_allowed_origin(origin, settings_module=None):
    if not origin:
        return False
    if origin == 'null':
        return True
    if _LOCAL_ORIGIN_RE.match(origin) or _VERCEL_ORIGIN_RE.match(origin):
        return True
    if settings_module is not None:
        extra = getattr(settings_module, 'CORS_ALLOWED_ORIGINS', []) or []
        return origin in extra
    return False


class ApiCorsMiddleware:
    """Attach CORS headers for the decoupled frontend and answer OPTIONS preflights."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.conf import settings

        origin = request.headers.get('Origin', '').strip()
        if request.method == 'OPTIONS' and request.path.startswith('/api/'):
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if request.path.startswith('/api/') or request.path.startswith('/media/'):
            if _is_allowed_origin(origin, settings):
                response['Access-Control-Allow-Origin'] = origin
                response['Access-Control-Allow-Credentials'] = 'true'
            elif origin:
                response['Access-Control-Allow-Origin'] = origin
            else:
                response['Access-Control-Allow-Origin'] = '*'
            response['Access-Control-Allow-Headers'] = (
                'Content-Type, Authorization, X-CSRFToken, X-Requested-With, X-Guest-Cart-Id'
            )
            response['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
            response['Vary'] = 'Origin'
            if request.path.startswith('/api/') and request.method == 'GET':
                response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
                response['Pragma'] = 'no-cache'
        return response

    def process_exception(self, request, exception):
        if request.path.startswith('/api/'):
            logger.exception("Unhandled API exception on %s %s", request.method, request.path)
            return JsonResponse(
                {
                    'success': False,
                    'message': f'{type(exception).__name__}: {exception}',
                },
                status=500,
            )
        return None


class BearerTokenAuthMiddleware:
    """Authenticate /api/ requests carrying Authorization: Bearer <token>."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/api/'):
            auth_header = request.headers.get('Authorization', '').strip()
            if auth_header.lower().startswith('bearer '):
                token_key = auth_header[7:].strip()
                if token_key:
                    from .models import ApiAuthToken
                    token_obj = (
                        ApiAuthToken.objects.select_related('user')
                        .filter(key=token_key, user__is_active=True)
                        .first()
                    )
                    if token_obj:
                        request.user = token_obj.user
                        request._api_token = token_obj
        return self.get_response(request)
