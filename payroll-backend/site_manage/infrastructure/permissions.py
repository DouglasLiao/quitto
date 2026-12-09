from rest_framework import permissions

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
