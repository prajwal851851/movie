from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import AuthenticationFailed

class SafeJWTAuthentication(JWTAuthentication):
    """
    Optional JWT authentication that doesn't raise 401 if token is invalid.
    Instead, it just returns None, allowing the request to proceed as AnonymousUser.
    """
    def authenticate(self, request):
        try:
            return super().authenticate(request)
        except Exception:
            # We catch all exceptions (expired, invalid, missing header)
            # and return None to indicate authentication was not successful
            # but we don't want to halt the request.
            return None
