# Who may do what. Anything not listed here is refused.

from rest_framework import permissions

from .models import GovernmentOfficial, UserProfile

READ = {'list', 'retrieve'}
ALL = READ | {'create', 'partial_update', 'destroy'}

ACCESS = {
    'individuals': {
        'public': READ | {'create', 'partial_update'},
        'government': ALL,
    },
    'critical-items': {'public': READ, 'merchant': READ, 'government': ALL},
    'merchants': {
        'public': READ,
        'merchant': READ | {'create', 'partial_update'},
        'government': ALL,
    },
    'merchant-stock': {
        'public': READ,
        'merchant': READ | {'create', 'partial_update'},
        'government': ALL,
    },
    'purchases': {
        'public': READ | {'create'},
        'merchant': READ | {'create', 'partial_update'},
        'government': ALL,
    },
    'vaccination-records': {
        'public': READ | {'upload_record'},
        'government': ALL | {'upload_record'},
    },
    'government-officials': {'government': READ | {'create', 'destroy'}},
    'access-logs': {'government': READ},
}


def get_role(user):
    """Return 'government', 'merchant' or 'public' for a logged-in user."""
    official = GovernmentOfficial.objects.filter(user=user).first()
    return official.role if official else 'public'


def get_profile(user):
    """Return the user's profile, creating it if missing (e.g. createsuperuser makes none)."""
    return UserProfile.objects.get_or_create(user=user)[0]


# Checks the action. Which records a user can reach is decided by get_queryset in views.py.
class RoleBasedPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        allowed = ACCESS.get(view.basename, {}).get(get_role(request.user), set())
        return view.action in allowed
