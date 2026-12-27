# Rate limits (the numbers are in settings.py, DEFAULT_THROTTLE_RATES)

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from .permissions import get_role


# Slows down password guessing
class LoginThrottle(AnonRateThrottle):
    scope = 'login'


# Slows down mass account creation
class RegisterThrottle(AnonRateThrottle):
    scope = 'register'


# "Already registered" replies could be used to test lists of IDs, so limit the attempts
class IdentityThrottle(UserRateThrottle):
    scope = 'identity'

    def allow_request(self, request, view):
        if view.action not in ('create', 'partial_update') or get_role(request.user) == 'government':
            return True
        return super().allow_request(request, view)
