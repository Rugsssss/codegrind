from django.shortcuts import get_object_or_404

from django.db.models import OuterRef, Q, Subquery, Sum

from rest_framework.exceptions import APIException, ValidationError
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    RetrieveAPIView,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from questions import judge0
from questions.execution import run_test_cases, sample_test_cases
from questions.models import Company, CompanyTopicScore, Question, Submission, SubmissionTestResult
from questions.serializers import (
    QuestionSerializer,
    SampleTestCaseSerializer,
    SubmissionSerializer,
)
from questions.resources import topic_resources
from questions.services import get_recommended_questions
from progress.services import record_submission_progress
from rest_framework.throttling import ScopedRateThrottle



class QuestionListView(ListAPIView):
    serializer_class = QuestionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = (
            Question.objects
            .filter(is_published=True)
            .prefetch_related(
                "question_topics__topic"
            )
            .order_by("title")
        )

        difficulty = self.request.query_params.get(
            "difficulty"
        )

        topic = self.request.query_params.get(
            "topic"
        )

        search = self.request.query_params.get(
            "search"
        )

        solved = self.request.query_params.get(
            "solved"
        )

        if difficulty:
            difficulty = difficulty.upper()

            valid_difficulties = {
                choice
                for choice, _ in Question.Difficulty.choices
            }

            if difficulty not in valid_difficulties:
                raise ValidationError(
                    {
                        "difficulty":
                        "Unsupported difficulty."
                    }
                )

            queryset = queryset.filter(
                difficulty=difficulty
            )

        if topic:
            queryset = queryset.filter(
                question_topics__topic__name__iexact=topic
            )

        if search:
            queryset = queryset.filter(
                Q(title__icontains=search)
                | Q(description__icontains=search)
            )

        if solved:
            solved = solved.lower()

            if solved not in {"true", "false"}:
                raise ValidationError(
                    {
                        "solved":
                        "Use true or false."
                    }
                )

            if solved == "true":
                queryset = queryset.filter(
                    user_progress__user=self.request.user,
                    user_progress__first_solved_at__isnull=False,
                )

            if solved == "false":
                queryset = queryset.exclude(
                    user_progress__user=self.request.user,
                    user_progress__first_solved_at__isnull=False,
                )

        company = self.request.query_params.get(
            "company"
        )

        if company:
            company_score = (
                CompanyTopicScore.objects
                .filter(
                    company__name__iexact=company,
                    topic__question_topics__question=OuterRef("pk"),
                )
                .values("company")
                .annotate(total=Sum("score"))
                .values("total")
            )

            queryset = (
                queryset
                .annotate(
                    recommendation_score=Subquery(company_score)
                )
                .filter(
                    recommendation_score__isnull=False
                )
                .order_by(
                    "-recommendation_score",
                    "title",
                )
            )

        return queryset.distinct()


class QuestionDetailView(RetrieveAPIView):
    serializer_class = QuestionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Question.objects.filter(is_published=True).prefetch_related(
            "question_topics__topic"
        )


class RecommendedQuestionListView(ListAPIView):
    serializer_class = QuestionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        company_name = self.request.user.target_company

        if not company_name:
            raise ValidationError(
                {
                    "detail": (
                        "Set a target company before "
                        "requesting recommendations."
                    )
                }
            )

        if not Company.objects.filter(
            name=company_name
        ).exists():
            raise ValidationError(
                {
                    "detail": (
                        f"Unsupported target company: "
                        f"{company_name}"
                    )
                }
            )

        return get_recommended_questions(
            company_name=company_name,
            limit=10,
        )


class CodeRunnerUnavailable(APIException):
    status_code = 503
    default_detail = (
        "The code runner is unavailable right now. "
        "Your code wasn't graded; please try again in a moment."
    )
    default_code = "code_runner_unavailable"


def _require_supported_language(language):
    if language not in judge0.LANGUAGE_IDS:
        raise ValidationError(
            {
                "detail": (
                    f"{language} isn't auto-graded yet — "
                    f"supported languages: {', '.join(judge0.LANGUAGE_IDS)}"
                )
            }
        )


class QuestionRunView(APIView):
    """Quick, non-persisted check against a question's sample test cases —
    backs the editor's "Run Code" button (as opposed to a graded Submit)."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "judge0_run"

    def post(self, request, question_id):
        question = get_object_or_404(Question, pk=question_id, is_published=True)
        language = request.data.get("language", "")
        source_code = request.data.get("source_code", "")

        _require_supported_language(language)

        try:
            graded = run_test_cases(language, source_code, sample_test_cases(question))
        except judge0.Judge0Error:
            raise CodeRunnerUnavailable()

        return Response(
            [
                {
                    "test_case": SampleTestCaseSerializer(g["test_case"]).data,
                    "passed": g["passed"],
                    "actual_output": g["actual_output"],
                    "error_message": g["error_message"],
                    "execution_time_ms": g["time_ms"],
                }
                for g in graded
            ]
        )


class SubmissionCreateView(ListCreateAPIView):
    serializer_class = SubmissionSerializer
    permission_classes = [IsAuthenticated]

    throttle_scope = "judge0_submit"
        
    def get_throttles(self):
        if self.request.method == "POST":
            return [ScopedRateThrottle()]
        return []

    def get_queryset(self):
        return Submission.objects.filter(
            user=self.request.user,
            question_id=self.kwargs["question_id"],
        ).order_by(
            "-created_at",
            "-id",
        )

    def perform_create(self, serializer):
        question = get_object_or_404(
            Question,
            pk=self.kwargs["question_id"],
            is_published=True,
        )
        _require_supported_language(serializer.validated_data.get("language", ""))

        test_cases = list(question.test_cases.all())
        submission = serializer.save(
            user=self.request.user,
            question=question,
            total_tests=len(test_cases),
        )

        try:
            graded = run_test_cases(submission.language, submission.source_code, test_cases)
        except judge0.Judge0Error:
            # Keep the attempt on record as ERROR (not stuck PENDING); no XP,
            # no attempt counted, since record_submission_progress never runs.
            submission.status = Submission.Status.ERROR
            submission.save(update_fields=["status"])
            raise CodeRunnerUnavailable()

        SubmissionTestResult.objects.bulk_create(
            SubmissionTestResult(
                submission=submission,
                test_case=g["test_case"],
                passed=g["passed"],
                actual_output=g["actual_output"],
                error_message=g["error_message"] or "",
                execution_time_ms=g["time_ms"],
            )
            for g in graded
        )

        passed_tests = sum(1 for g in graded if g["passed"])
        submission.passed_tests = passed_tests
        submission.status = (
            Submission.Status.PASSED
            if test_cases and passed_tests == len(test_cases)
            else Submission.Status.FAILED
        )
        submission.save()
        xp_earned = record_submission_progress(
            submission
        )

        submission.xp_earned = xp_earned

        submission.save(
            update_fields=[
                "xp_earned",
                "rewards",
            ]
        )


class SubmissionDetailView(RetrieveAPIView):
    serializer_class = SubmissionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Submission.objects.filter(
            user=self.request.user
        ).select_related(
            "question"
        )


class QuestionResourcesView(APIView):
    """GitHub repositories for the question's main topic (non-essential;
    always 200, with available=false when GitHub can't be reached)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, question_id):
        question = get_object_or_404(Question, pk=question_id, is_published=True)
        first_topic = (
            question.question_topics.select_related("topic")
            .order_by("topic__name")
            .first()
        )
        topic = first_topic.topic.name if first_topic else question.title

        return Response(topic_resources(topic))
