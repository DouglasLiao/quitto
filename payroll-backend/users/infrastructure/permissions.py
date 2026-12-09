"""
Role-based DRF permission classes.

T-19: these live with `UserRole`, in the `users` app that owns the roles.
`site_manage` imports them from here (the allowed site_manage -> users
direction, ADR 0009). They used to live in `site_manage` and reach `users`
views through a re-export shim in `users/api/permissions.py`, which hid a
users -> site_manage dependency.
"""

from rest_framework import permissions

from users.infrastructure.models import UserRole

# ==============================================================================
# PERMISSION CLASSES
# ==============================================================================


class IsSuperAdmin(permissions.BasePermission):
    """Super Admin only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == UserRole.SUPER_ADMIN


class IsCustomerAdmin(permissions.BasePermission):
    """Customer Admin only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == UserRole.CUSTOMER_ADMIN


class IsProvider(permissions.BasePermission):
    """Provider only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == UserRole.PROVIDER


class IsCustomerAdminOrReadOnly(permissions.BasePermission):
    """Reads for any authenticated user; writes for Customer Admin only."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user.is_authenticated
        return request.user.is_authenticated and request.user.role == UserRole.CUSTOMER_ADMIN
