from django.urls import path

from .views import (
    ModeratorPublishView,
    ModeratorQuestionDetailView,
    ModeratorQuestionListCreateView,
    ModeratorStatusView,
    ModeratorSummaryView,
    ModeratorTestCaseDetailView,
    ModeratorTestCaseListCreateView,
    ModeratorTopicsView,
    ModeratorUnpublishView,
)

urlpatterns = [
    path("me/", ModeratorStatusView.as_view(), name="moderator-me"),
    path("summary/", ModeratorSummaryView.as_view(), name="moderator-summary"),
    path("topics/", ModeratorTopicsView.as_view(), name="moderator-topics"),
    path("questions/", ModeratorQuestionListCreateView.as_view(), name="moderator-questions"),
    path("questions/<int:pk>/", ModeratorQuestionDetailView.as_view(), name="moderator-question-detail"),
    path("questions/<int:pk>/publish/", ModeratorPublishView.as_view(), name="moderator-publish"),
    path("questions/<int:pk>/unpublish/", ModeratorUnpublishView.as_view(), name="moderator-unpublish"),
    path("questions/<int:question_id>/tests/", ModeratorTestCaseListCreateView.as_view(), name="moderator-test-list"),
    path("tests/<int:pk>/", ModeratorTestCaseDetailView.as_view(), name="moderator-test-detail"),
]
