"""
Role checks. These run on the SERVER for every request,
so hiding a button in the UI is never the only protection.
"""
from rest_framework.permissions import BasePermission

from .models import User


class IsOrgMember(BasePermission):
    """Logged in AND belongs to an organisation. Used on every API."""
    message = "You must belong to an organisation."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.organisation_id)


class IsDesigner(IsOrgMember):
    message = "Only designers can do this."

    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.user.role == User.Role.DESIGNER
        )


class IsReviewer(IsOrgMember):
    message = "Only reviewers can do this."

    def has_permission(self, request, view):
        return (
            super().has_permission(request, view)
            and request.user.role == User.Role.REVIEWER
        )
