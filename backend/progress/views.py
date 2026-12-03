from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from questions.models import (
    Company,
    CompanyTopicScore,
    Question,
    Submission,
    Topic,
)

from .models import (
    UserProgress,
    UserQuestionProgress,
)
from .badges import badge_list
from .services import daily_question, level_info, DAILY_MULTIPLIER


def _xp_last_7_days(user):
    """XP earned per day for the last 7 days (oldest first, today last),
    including zero days, for the dashboard sparkline."""
    today = timezone.localdate()
    start = today - timedelta(days=6)

    totals = dict(
        Submission.objects
        .filter(user=user, created_at__date__gte=start)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(xp=Sum("xp_earned"))
        .values_list("day", "xp")
    )

    return [
        {"date": day.isoformat(), "xp": totals.get(day) or 0}
        for day in (start + timedelta(days=offset) for offset in range(7))
    ]


CALENDAR_DAYS = 16 * 7


def _activity_calendar(user):
    """Passed submissions per day for the last 16 weeks (oldest first),
    for the profile heatmap."""
    today = timezone.localdate()
    start = today - timedelta(days=CALENDAR_DAYS - 1)

    counts = dict(
        Submission.objects
        .filter(
            user=user,
            status=Submission.Status.PASSED,
            created_at__date__gte=start,
        )
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(n=Count("id"))
        .values_list("day", "n")
    )

    return [
        {"date": day.isoformat(), "count": counts.get(day, 0)}
        for day in (start + timedelta(days=offset) for offset in range(CALENDAR_DAYS))
    ]


def _company_readiness(user, topic_progress):
    """How prepared the user is for their target company: topic completion
    weighted by how much that company asks about each topic, plus the two
    topics where solving more would help most."""
    company = Company.objects.filter(name=user.target_company).first()
    if company is None:
        return None

    completion = {t["topic"]: t["percentage"] for t in topic_progress}
    weights = {
        name: float(score)
        for name, score in CompanyTopicScore.objects
        .filter(company=company, topic__name__in=completion)
        .values_list("topic__name", "score")
        if score > 0
    }
    total_weight = sum(weights.values())
    if not total_weight:
        return None

    percent = sum(weight * completion[name] for name, weight in weights.items()) / total_weight
    focus = sorted(
        weights,
        key=lambda name: weights[name] * (100 - completion[name]),
        reverse=True,
    )

    return {
        "company": company.name,
        "percent": round(percent),
        "focus_topics": [name for name in focus if completion[name] < 100][:2],
    }


class CurrentUserProgressView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user_progress, _ = UserProgress.objects.get_or_create(
            user=request.user,
        )

        question_progress = (
            UserQuestionProgress.objects
            .filter(
                user=request.user,
            )
            .select_related(
                "question",
            )
        )

        solved_progress = question_progress.filter(
            first_solved_at__isnull=False,
        )

        questions_solved = solved_progress.count()

        questions_attempted = (
            question_progress.count()
        )

        total_questions = Question.objects.filter(is_published=True).count()

        solved_by_difficulty = {
            Question.Difficulty.EASY: 0,
            Question.Difficulty.MEDIUM: 0,
            Question.Difficulty.HARD: 0,
        }

        difficulty_counts = (
            solved_progress
            .values(
                "question__difficulty"
            )
            .annotate(
                count=Count("id")
            )
        )

        for row in difficulty_counts:
            solved_by_difficulty[
                row["question__difficulty"]
            ] = row["count"]

        total_by_difficulty = {
            difficulty: 0
            for difficulty in solved_by_difficulty
        }

        for row in (
            Question.objects
            .filter(is_published=True)
            .values("difficulty")
            .annotate(count=Count("id"))
        ):
            total_by_difficulty[
                row["difficulty"]
            ] = row["count"]

        continue_progress = (
            question_progress
            .filter(
                first_solved_at__isnull=True,
            )
            .order_by(
                "-updated_at"
            )
            .first()
        )

        continue_question = None

        if continue_progress:
            continue_question = {
                "question_id": (
                    continue_progress.question.id
                ),
                "title": (
                    continue_progress.question.title
                ),
                "difficulty": (
                    continue_progress.question.difficulty
                ),
                "best_passed_tests": (
                    continue_progress.best_passed_tests
                ),
                "total_tests": (
                    continue_progress.total_tests
                ),
                "last_worked_at": (
                    continue_progress.updated_at
                ),
            }

        topics = (
            Topic.objects
            .annotate(
                total_questions=Count(
                    "question_topics__question",
                    filter=Q(question_topics__question__is_published=True),
                    distinct=True,
                ),
                solved_questions=Count(
                    "question_topics__question",
                    filter=Q(
                        question_topics__question__is_published=True,
                        question_topics__question__user_progress__user=(
                            request.user
                        ),
                        question_topics__question__user_progress__first_solved_at__isnull=False,
                    ),
                    distinct=True,
                ),
            )
            .filter(
                total_questions__gt=0,
            )
            .order_by(
                "name"
            )
        )

        topic_progress = []

        for topic in topics:
            percentage = round(
                (
                    topic.solved_questions
                    / topic.total_questions
                )
                * 100,
                1,
            )

            topic_progress.append(
                {
                    "topic": topic.name,
                    "solved": topic.solved_questions,
                    "total": topic.total_questions,
                    "percentage": percentage,
                }
            )

        return Response(
            {
                "total_xp": user_progress.total_xp,
                "level": level_info(
                    user_progress.total_xp
                ),
                "current_streak": (
                    user_progress.current_streak
                ),
                "longest_streak": (
                    user_progress.longest_streak
                ),
                "last_solved_date": (
                    user_progress.last_solved_date
                ),
                "questions_solved": questions_solved,
                "questions_attempted": (
                    questions_attempted
                ),
                "total_questions": total_questions,
                "solved_by_difficulty": (
                    solved_by_difficulty
                ),
                "total_by_difficulty": (
                    total_by_difficulty
                ),
                "continue_question": (
                    continue_question
                ),
                "topic_progress": (
                    topic_progress
                ),
                "xp_last_7_days": _xp_last_7_days(
                    request.user
                ),
                "streak_freezes": user_progress.streak_freezes,
                "company_readiness": _company_readiness(
                    request.user,
                    topic_progress,
                ),
                "activity_calendar": _activity_calendar(
                    request.user
                ),
            }
        )


class CurrentUserActivityView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        submissions = (
            Submission.objects
            .filter(
                user=request.user,
            )
            .select_related(
                "question",
            )
            .order_by(
                "-created_at"
            )[:10]
        )

        data = [
            {
                "submission_id": submission.id,
                "question_id": submission.question.id,
                "question_title": (
                    submission.question.title
                ),
                "difficulty": (
                    submission.question.difficulty
                ),
                "status": submission.status,
                "passed_tests": (
                    submission.passed_tests
                ),
                "total_tests": (
                    submission.total_tests
                ),
                "xp_earned": (
                    submission.xp_earned
                ),
                "created_at": (
                    submission.created_at
                ),
            }
            for submission in submissions
        ]

        return Response(data)


class DailyChallengeView(APIView):
    """Today's challenge question (the same for everyone), whether the user
    has solved it, and when the next one starts."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        question = daily_question()
        if question is None:
            return Response(None)

        today = timezone.localdate()
        solved_at = (
            UserQuestionProgress.objects
            .filter(user=request.user, question=question)
            .values_list("first_solved_at", flat=True)
            .first()
        )
        tomorrow = timezone.make_aware(
            timezone.datetime.combine(today + timedelta(days=1), timezone.datetime.min.time())
        )

        return Response(
            {
                "date": today,
                "question": {
                    "id": question.id,
                    "title": question.title,
                    "difficulty": question.difficulty,
                },
                "multiplier": DAILY_MULTIPLIER,
                # Solved before today = no bonus left; solved today = done.
                "status": (
                    "OPEN" if solved_at is None
                    else "DONE" if timezone.localtime(solved_at).date() == today
                    else "ALREADY_SOLVED"
                ),
                "resets_at": tomorrow,
            }
        )


class BadgeListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(badge_list(request.user))

