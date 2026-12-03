from django.conf import settings
from django.db import models

from questions.models import Question


class UserProgress(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="progress",
    )

    total_xp = models.PositiveIntegerField(
        default=0,
    )

    current_streak = models.PositiveIntegerField(
        default=0,
    )

    longest_streak = models.PositiveIntegerField(
        default=0,
    )

    last_solved_date = models.DateField(
        null=True,
        blank=True,
    )

    # Earned at every 7th day of a streak (max 2); one is spent
    # automatically to cover a single missed day.
    streak_freezes = models.PositiveSmallIntegerField(
        default=0,
    )

    def __str__(self):
        return f"{self.user} - {self.total_xp} XP"


class UserQuestionProgress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="question_progress",
    )

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="user_progress",
    )

    best_passed_tests = models.PositiveIntegerField(
        default=0,
    )

    total_tests = models.PositiveIntegerField(
        default=0,
    )

    xp_awarded = models.PositiveIntegerField(
        default=0,
    )

    attempt_count = models.PositiveIntegerField(
        default=0,
    )

    first_solved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Fastest passing run (sum of test execution times), for personal bests.
    best_runtime_ms = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "question"],
                name="unique_user_question_progress",
            )
        ]

    @property
    def is_solved(self):
        return self.first_solved_at is not None

    def __str__(self):
        return (
            f"{self.user} - "
            f"{self.question} - "
            f"{self.best_passed_tests}/{self.total_tests}"
        )


class UserBadge(models.Model):
    """An achievement a user has unlocked. Badge definitions (name, rule,
    icon) live in progress/badges.py; only the unlock is stored."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="badges",
    )

    code = models.CharField(
        max_length=40,
    )

    earned_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "code"],
                name="unique_user_badge",
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.code}"
