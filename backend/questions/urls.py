from django.urls import path

from questions.views import (
    QuestionDetailView,
    QuestionResourcesView,
    QuestionListView,
    QuestionRunView,
    RecommendedQuestionListView,
    SubmissionCreateView,
)


urlpatterns = [
    path(
        "",
        QuestionListView.as_view(),
        name="question-list",
    ),
    path(
        "recommendations/",
        RecommendedQuestionListView.as_view(),
        name="question-recommendations",
    ),
    path(
        "<int:question_id>/run/",
        QuestionRunView.as_view(),
        name="question-run",
    ),
    path(
        "<int:question_id>/submissions/",
        SubmissionCreateView.as_view(),
        name="submission-create",
    ),
    path(
        "<int:question_id>/resources/",
        QuestionResourcesView.as_view(),
        name="question-resources",
    ),
    path(
        "<int:pk>/",
        QuestionDetailView.as_view(),
        name="question-detail",
    ),
]