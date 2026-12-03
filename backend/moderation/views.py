from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from questions.models import Question, TestCase, Topic

from .permissions import IsContentModerator
from .serializers import ModeratorQuestionSerializer, ModeratorTestCaseSerializer


def moderator_questions():
    return Question.objects.prefetch_related("question_topics__topic").order_by("title")


def editable_question(pk):
    question = get_object_or_404(Question, pk=pk)
    if question.is_published:
        raise ValidationError({"detail": "Unpublish this question before editing its content or tests."})
    return question


class ModeratorStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"is_moderator": IsContentModerator().has_permission(request, self)})


class ModeratorSummaryView(APIView):
    permission_classes = [IsAuthenticated, IsContentModerator]

    def get(self, request):
        counts = Question.objects.aggregate(
            total=Count("id"),
            published=Count("id", filter=Q(is_published=True)),
        )
        return Response({
            "total_questions": counts["total"],
            "published_questions": counts["published"],
            "draft_questions": counts["total"] - counts["published"],
        })


class ModeratorTopicsView(APIView):
    permission_classes = [IsAuthenticated, IsContentModerator]

    def get(self, request):
        return Response(list(Topic.objects.order_by("name").values("id", "name")))


class ModeratorQuestionListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsContentModerator]
    serializer_class = ModeratorQuestionSerializer

    def get_queryset(self):
        return moderator_questions()


class ModeratorQuestionDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsContentModerator]
    serializer_class = ModeratorQuestionSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return moderator_questions()

    def get_object(self):
        obj = super().get_object()
        if self.request.method == "PATCH" and obj.is_published:
            raise ValidationError({"detail": "Unpublish this question before editing it."})
        return obj


class ModeratorTestCaseListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticated, IsContentModerator]
    serializer_class = ModeratorTestCaseSerializer

    def get_queryset(self):
        question = get_object_or_404(Question, pk=self.kwargs["question_id"])
        return question.test_cases.order_by("order", "id")

    def perform_create(self, serializer):
        question = editable_question(self.kwargs["question_id"])
        serializer.save(question=question)


class ModeratorTestCaseDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated, IsContentModerator]
    serializer_class = ModeratorTestCaseSerializer
    http_method_names = ["get", "patch", "delete", "head", "options"]
    queryset = TestCase.objects.all()

    def get_object(self):
        obj = super().get_object()
        if self.request.method in {"PATCH", "DELETE"}:
            editable_question(obj.question_id)
        return obj


class ModeratorPublishView(APIView):
    permission_classes = [IsAuthenticated, IsContentModerator]

    @transaction.atomic
    def post(self, request, pk):
        question = get_object_or_404(Question.objects.select_for_update(), pk=pk)
        if question.is_published:
            return Response({"id": question.id, "is_published": True})

        cases = list(question.test_cases.all())
        errors = []
        if not question.title.strip() or not question.description.strip():
            errors.append("A title and description are required.")
        if not question.question_topics.exists():
            errors.append("Choose at least one topic.")
        if len(cases) < 2:
            errors.append("At least two test cases are required.")
        if not any(not case.is_hidden for case in cases):
            errors.append("At least one public sample test is required.")
        if not any(case.is_hidden for case in cases):
            errors.append("At least one hidden grading test is required.")
        if len({case.property_name for case in cases}) > 1:
            errors.append("Manual questions must use the same function name in all tests.")
        if errors:
            raise ValidationError({"detail": errors})

        question.is_published = True
        question.save(update_fields=["is_published"])
        return Response({"id": question.id, "is_published": True})


class ModeratorUnpublishView(APIView):
    permission_classes = [IsAuthenticated, IsContentModerator]

    def post(self, request, pk):
        question = get_object_or_404(Question, pk=pk)
        question.is_published = False
        question.save(update_fields=["is_published"])
        return Response({"id": question.id, "is_published": False})
