from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("users.urls")),
    path("api/questions/", include("questions.urls")),
    path("api/submissions/", include("questions.submission_urls")),
    path("api/progress/", include("progress.urls")),
    path("api/social/", include("social.urls")),
    path("api/moderation/", include("moderation.urls")),
]
