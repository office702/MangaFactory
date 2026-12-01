"""Optional static bearer token (API_TOKEN in .env). Empty token = open (local dev only)."""
import hmac

from django.conf import settings
from rest_framework import authentication, exceptions, permissions


class StaticTokenAuthentication(authentication.BaseAuthentication):
    def authenticate(self, request):
        token = settings.API_TOKEN
        if not token:
            return None
        header = request.META.get("HTTP_AUTHORIZATION", "")
        supplied = header[7:].strip() if header.lower().startswith("bearer ") else request.GET.get("token", "")
        if not supplied:
            return None
        if not hmac.compare_digest(supplied, token):
            raise exceptions.AuthenticationFailed("invalid token")
        return ("token-user", supplied)

    def authenticate_header(self, request):
        return "Bearer"


class HasStaticToken(permissions.BasePermission):
    def has_permission(self, request, view):
        return not settings.API_TOKEN or request.auth is not None


def request_has_token(request) -> bool:
    """For plain Django views (SSE) that do not go through DRF."""
    token = settings.API_TOKEN
    if not token:
        return True
    header = request.META.get("HTTP_AUTHORIZATION", "")
    supplied = header[7:].strip() if header.lower().startswith("bearer ") else request.GET.get("token", "")
    return bool(supplied) and hmac.compare_digest(supplied, token)
