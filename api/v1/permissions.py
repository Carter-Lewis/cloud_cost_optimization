from rest_framework.permissions import BasePermission

from apps.accounts.models import Membership


class IsOrganizationMember(BasePermission):
    """Allows access only to authenticated users who are members of the org in the URL."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        slug = view.kwargs.get("slug")
        return Membership.objects.filter(
            user=request.user,
            organization__slug=slug,
        ).exists()
