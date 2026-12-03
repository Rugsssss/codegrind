from django.urls import path

from .views import (
    BadgeListView,
    CurrentUserActivityView,
    CurrentUserProgressView,
    DailyChallengeView,
)


urlpatterns = [
    path(
        "me/",
        CurrentUserProgressView.as_view(),
        name="current-user-progress",
    ),
    path(
        "activity/",
        CurrentUserActivityView.as_view(),
        name="current-user-activity",
    ),
    path(
        "daily/",
        DailyChallengeView.as_view(),
        name="daily-challenge",
    ),
    path(
        "badges/",
        BadgeListView.as_view(),
        name="badges",
    ),
]