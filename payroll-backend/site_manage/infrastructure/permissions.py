from functools import wraps

from rest_framework import permissions, status
from rest_framework.response import Response

# ==============================================================================
# PERMISSION CLASSES
# ==============================================================================


class IsSuperAdmin(permissions.BasePermission):
    """Super Admin only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "SUPER_ADMIN"


class IsCustomerAdmin(permissions.BasePermission):
    """Customer Admin only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "CUSTOMER_ADMIN"


class IsProvider(permissions.BasePermission):
    """Provider only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "PROVIDER"


class IsCustomerAdminOrReadOnly(permissions.BasePermission):
    """Reads for any authenticated user; writes for Customer Admin only."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user.is_authenticated
        return request.user.is_authenticated and request.user.role == "CUSTOMER_ADMIN"


# ==============================================================================
# ROLE VALIDATION DECORATORS
# ==============================================================================


def require_role(*allowed_roles):
    """
    Decorator that validates the user's role in function-based views.

    Usage:
        @api_view(['GET'])
        @require_role('SUPER_ADMIN')
        def my_view(request):
            ...

        @api_view(['POST'])
        @require_role('CUSTOMER_ADMIN', 'SUPER_ADMIN')
        def another_view(request):
            ...
    """

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return Response(
                    {"error": "Authentication required"},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            if request.user.role not in allowed_roles:
                return Response(
                    {
                        "error": f"Access denied. Allowed roles: {', '.join(allowed_roles)}"
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


def super_admin_only(view_func):
    """Decorator for Super Admin-only endpoints."""
    return require_role("SUPER_ADMIN")(view_func)


def customer_admin_only(view_func):
    """Decorator for Customer Admin-only endpoints."""
    return require_role("CUSTOMER_ADMIN")(view_func)


def provider_only(view_func):
    """Decorator for Provider-only endpoints."""
    return require_role("PROVIDER")(view_func)


def admin_only(view_func):
    """Decorator for Super Admin or Customer Admin endpoints."""
    return require_role("SUPER_ADMIN", "CUSTOMER_ADMIN")(view_func)
