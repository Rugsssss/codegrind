from django.urls import path

from questions.views import SubmissionDetailView


urlpatterns = [
    path(
        "<int:pk>/",
        SubmissionDetailView.as_view(),
        name="submission-detail",
    ),
]