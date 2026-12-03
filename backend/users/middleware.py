from django.contrib.auth import get_user_model
from django.utils import timezone

from .presence import LAST_SEEN_RESOLUTION


class LastSeenMiddleware:
   

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            now = timezone.now()
            if user.last_seen is None or now - user.last_seen >= LAST_SEEN_RESOLUTION:
                # update() skips save() signals and touches one column only.
                get_user_model().objects.filter(pk=user.pk).update(last_seen=now)

        return response
