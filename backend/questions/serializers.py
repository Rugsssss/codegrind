from rest_framework import serializers

from questions.execution import generate_stub, sample_test_cases
from questions.models import (
    Question,
    Submission,
    SubmissionTestResult,
    TestCase,
)
from questions.services import get_top_companies_for_question
from progress.models import UserQuestionProgress
from progress.services import MAX_XP_BY_DIFFICULTY, attempt_multiplier_percent, xp_breakdown


class SampleTestCaseSerializer(serializers.ModelSerializer):
    class Meta:
        model = TestCase
        fields = ["id", "description", "input_data", "expected_output"]


class QuestionSerializer(serializers.ModelSerializer):
    topics = serializers.SerializerMethodField()
    is_solved = serializers.SerializerMethodField()
    top_companies = serializers.SerializerMethodField()
    sample_test_cases = serializers.SerializerMethodField()
    max_xp = serializers.SerializerMethodField()
    attempt_count = serializers.SerializerMethodField()
    next_attempt_multiplier_percent = serializers.SerializerMethodField()
    starter_code = serializers.SerializerMethodField()
    recommendation_score = serializers.DecimalField(
        max_digits=8,
        decimal_places=2,
        read_only=True,
        required=False,
    )

    class Meta:
        model = Question
        fields = [
            "id",
            "title",
            "description",
            "difficulty",
            "topics",
            "is_solved",
            "top_companies",
            "source_name",
            "source_url",
            "source_license",
            "recommendation_score",
            "max_xp",
            "attempt_count",
            "next_attempt_multiplier_percent",
            "sample_test_cases",
            "starter_code",
        ]

    def get_topics(self, obj):
        return [
            question_topic.topic.name
            for question_topic in obj.question_topics.all()
        ]

    def get_is_solved(self, obj):
        user = self.context["request"].user
        return Submission.objects.filter(
            user=user,
            question=obj,
            status=Submission.Status.PASSED,
        ).exists()

    def get_top_companies(self, obj):
        return get_top_companies_for_question(obj)

    def get_sample_test_cases(self, obj):
        return SampleTestCaseSerializer(sample_test_cases(obj), many=True).data

    def get_max_xp(self, obj):
        return MAX_XP_BY_DIFFICULTY[obj.difficulty]

    def get_attempt_count(self, obj):
        progress = UserQuestionProgress.objects.filter(
            user=self.context["request"].user,
            question=obj,
        ).first()
        return progress.attempt_count if progress else 0

    def get_next_attempt_multiplier_percent(self, obj):
        return attempt_multiplier_percent(self.get_attempt_count(obj) + 1)

    def get_starter_code(self, obj):
        sample = next(iter(sample_test_cases(obj)), None)
        return generate_stub(sample) if sample else ""


class SubmissionTestResultSerializer(serializers.ModelSerializer):
    test_case = serializers.SerializerMethodField()

    class Meta:
        model = SubmissionTestResult
        fields = [
            "test_case",
            "passed",
            "actual_output",
            "error_message",
            "execution_time_ms",
        ]

    def get_test_case(self, obj):
        # Hidden cases are the grading set: reveal that they exist and what
        # they check, never their inputs or expected outputs.
        if obj.test_case.is_hidden:
            return {
                "id": obj.test_case.id,
                "description": obj.test_case.description,
                "is_hidden": True,
            }
        return {
            **SampleTestCaseSerializer(obj.test_case).data,
            "is_hidden": False,
        }


class SubmissionSerializer(serializers.ModelSerializer):
    question_title = serializers.CharField(
        source="question.title",
        read_only=True,
    )

    question_difficulty = serializers.CharField(
        source="question.difficulty",
        read_only=True,
    )

    question_topics = serializers.SerializerMethodField()

    is_first_solve = serializers.SerializerMethodField()

    question_progress = serializers.SerializerMethodField()

    xp_value = serializers.SerializerMethodField()

    xp_breakdown = serializers.SerializerMethodField()

    previous_xp_value = serializers.SerializerMethodField()

    test_results = SubmissionTestResultSerializer(
        many=True,
        read_only=True,
    )

    def get_question_topics(self, obj):
        return [
            question_topic.topic.name
            for question_topic in obj.question.question_topics.all()
        ]

    def get_xp_breakdown(self, obj):
        attempt_number = Submission.objects.filter(
            user=obj.user,
            question=obj.question,
            id__lte=obj.id,
        ).count()

        return xp_breakdown(
            obj.question.difficulty,
            obj.passed_tests,
            obj.total_tests,
            attempt_number,
        )

    def get_xp_value(self, obj):
        return self.get_xp_breakdown(obj)["xp"]

    def get_previous_xp_value(self, obj):
        previous = Submission.objects.filter(
            user=obj.user,
            question=obj.question,
            id__lt=obj.id,
        ).order_by("-id").first()

        if previous is None:
            return None

        return self.get_xp_value(previous)

    def get_question_progress(self, obj):
        progress = UserQuestionProgress.objects.filter(
            user=obj.user,
            question=obj.question,
        ).first()

        if progress is None:
            return None

        return {
            "first_solved_at": progress.first_solved_at,
            "attempt_count": progress.attempt_count,
            "best_passed_tests": progress.best_passed_tests,
        }

    def get_is_first_solve(self, obj):
        return (
            obj.status == Submission.Status.PASSED
            and not Submission.objects.filter(
                user=obj.user,
                question=obj.question,
                status=Submission.Status.PASSED,
                id__lt=obj.id,
            ).exists()
        )

    class Meta:
        model = Submission

        fields = [
            "id",
            "question",
            "question_title",
            "question_difficulty",
            "question_topics",
            "is_first_solve",
            "question_progress",
            "language",
            "source_code",
            "status",
            "passed_tests",
            "total_tests",
            "xp_earned",
            "xp_value",
            "previous_xp_value",
            "xp_breakdown",
            "rewards",
            "created_at",
            "test_results",
        ]

        read_only_fields = [
            "id",
            "question",
            "question_title",
            "question_difficulty",
            "question_topics",
            "is_first_solve",
            "question_progress",
            "status",
            "passed_tests",
            "total_tests",
            "xp_earned",
            "xp_value",
            "previous_xp_value",
            "xp_breakdown",
            "rewards",
            "created_at",
            "test_results",
        ]