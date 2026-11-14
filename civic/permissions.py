from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import StakeholderUser as U

STAFF_ROLES = (U.Role.MUNICIPAL_AUDITOR, U.Role.NATIONAL_ADMIN, U.Role.AGENT_SERVICE)


class _RolePermission(BasePermission):
    allowed_roles: tuple = ()

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role in self.allowed_roles)


class IsCitizen(_RolePermission):
    allowed_roles = (U.Role.CITIZEN,)

class IsMunicipalAuditor(_RolePermission):
    allowed_roles = (U.Role.MUNICIPAL_AUDITOR,)

class IsNationalAdmin(_RolePermission):
    allowed_roles = (U.Role.NATIONAL_ADMIN,)

class IsAgentService(_RolePermission):
    allowed_roles = (U.Role.AGENT_SERVICE,)

class IsStaffRole(_RolePermission):
    allowed_roles = STAFF_ROLES

class IsAgentOrAdmin(_RolePermission):
    allowed_roles = (U.Role.AGENT_SERVICE, U.Role.NATIONAL_ADMIN)


class ReadOnlyOrStaff(BasePermission):
    """Lecture pour tout utilisateur connecté, écriture réservée au staff."""

    def has_permission(self, request, view):
        u = request.user
        if not (u and u.is_authenticated):
            return False
        return request.method in SAFE_METHODS or u.role in STAFF_ROLES