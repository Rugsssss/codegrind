from rest_framework.permissions import BasePermission


MODERATOR_GROUP = "Content Moderator"


class IsContentModerator(BasePermission):
    message = "You do not have content moderator access."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_active
            and (
                request.user.is_superuser
                or request.user.groups.filter(name=MODERATOR_GROUP).exists()
            )
        )
