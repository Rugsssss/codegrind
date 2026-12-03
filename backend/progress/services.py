from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from questions.models import Question
from social.models import Notification
from social.services import check_group_goals, has_active_group_goal

from .badges import award_badges

from .models import (
    UserProgress,
    UserQuestionProgress,
)


MAX_XP_BY_DIFFICULTY = {
    Question.Difficulty.EASY: 50,
    Question.Difficulty.MEDIUM: 100,
    Question.Difficulty.HARD: 150,
}

MAX_STREAK_FREEZES = 2

STREAK_MILESTONES = [
    3,
    7,
    14,
    30,
    100,
]

FREE_ATTEMPTS = 2
ATTEMPT_PENALTY_PERCENT = 5
MIN_ATTEMPT_MULTIPLIER_PERCENT = 50


def attempt_multiplier_percent(attempt_number):
    extra_attempts = max(
        attempt_number - FREE_ATTEMPTS,
        0,
    )

    return max(
        100 - extra_attempts * ATTEMPT_PENALTY_PERCENT,
        MIN_ATTEMPT_MULTIPLIER_PERCENT,
    )


def xp_breakdown(
    difficulty,
    passed_tests,
    total_tests,
    attempt_number=1,
):
    """Every step of the XP math, so the UI can show users how
    their score was reached. calculate_question_xp() is the total."""
    max_xp = MAX_XP_BY_DIFFICULTY[difficulty]
    progress_xp_pool = max_xp // 2

    passed_tests = min(
        passed_tests,
        max(total_tests, 0),
    )

    full_solve = (
        total_tests > 0
        and passed_tests == total_tests
    )

    if total_tests <= 0:
        test_xp = 0
    elif full_solve:
        test_xp = max_xp
    else:
        test_xp = (
            progress_xp_pool
            * passed_tests
            // total_tests
        )

    multiplier = attempt_multiplier_percent(
        attempt_number
    )

    return {
        "max_xp": max_xp,
        "progress_xp_pool": progress_xp_pool,
        "passed_tests": passed_tests,
        "total_tests": total_tests,
        "full_solve": full_solve,
        "test_xp": test_xp,
        "attempt_number": attempt_number,
        "free_attempts": FREE_ATTEMPTS,
        "attempt_penalty_percent": ATTEMPT_PENALTY_PERCENT,
        "min_attempt_multiplier_percent": (
            MIN_ATTEMPT_MULTIPLIER_PERCENT
        ),
        "attempt_multiplier_percent": multiplier,
        "xp": test_xp * multiplier // 100,
    }


def calculate_question_xp(
    difficulty,
    passed_tests,
    total_tests,
    attempt_number=1,
):
    return xp_breakdown(
        difficulty,
        passed_tests,
        total_tests,
        attempt_number,
    )["xp"]


FIRST_LEVEL_XP = 100
LEVEL_XP_INCREMENT = 50

# (minimum level, title), highest first.
LEVEL_TITLES = [
    (13, "Principal"),
    (10, "Staff"),
    (7, "Senior"),
    (5, "Mid-level"),
    (3, "Junior"),
    (1, "Intern"),
]


def level_title(level):
    return next(title for minimum, title in LEVEL_TITLES if level >= minimum)


def level_info(total_xp):
    """Level 2 costs 100 XP and each level after costs 50 more than the
    last (thresholds 100, 250, 450, 700, ...). Derived from total_xp on
    the fly so it can never drift from the XP actually earned."""
    level = 1
    level_start_xp = 0
    xp_for_next_level = FIRST_LEVEL_XP

    while total_xp >= level_start_xp + xp_for_next_level:
        level_start_xp += xp_for_next_level
        level += 1
        xp_for_next_level += LEVEL_XP_INCREMENT

    return {
        "level": level,
        "title": level_title(level),
        "xp_into_level": total_xp - level_start_xp,
        "xp_for_next_level": xp_for_next_level,
    }


# --- daily challenge ------------------------------------------------------------

DAILY_MULTIPLIER = 2
GROUP_GOAL_BOOST_PERCENT = 10


def daily_question():
    """Today's challenge question (patched out in tests that check exact XP)."""
    return pick_daily_question(timezone.localdate())


def pick_daily_question(date):
    """The same published question for everyone on a given date, rotating
    through the catalogue (no table to maintain)."""
    # ponytail: rotation shifts if a moderator (un)publishes mid-day; store
    # the pick per date if that ever matters.
    questions = Question.objects.filter(is_published=True).order_by("id")
    count = questions.count()
    if count == 0:
        return None
    return questions[date.toordinal() % count]


def _update_streak(user_progress):
    today = timezone.localdate()

    if user_progress.last_solved_date == today:
        return

    yesterday = today - timedelta(days=1)
    freeze_used = False

    if user_progress.last_solved_date == yesterday:
        user_progress.current_streak += 1
    elif (
        user_progress.last_solved_date == today - timedelta(days=2)
        and user_progress.streak_freezes > 0
    ):
        # Missed exactly one day: a freeze covers it.
        user_progress.streak_freezes -= 1
        user_progress.current_streak += 1
        freeze_used = True
    else:
        user_progress.current_streak = 1

    if user_progress.current_streak % 7 == 0:
        user_progress.streak_freezes = min(
            user_progress.streak_freezes + 1,
            MAX_STREAK_FREEZES,
        )

    user_progress.longest_streak = max(
        user_progress.longest_streak,
        user_progress.current_streak,
    )

    user_progress.last_solved_date = today

    if (
        user_progress.current_streak
        in STREAK_MILESTONES
    ):
        Notification.objects.create(
            recipient=user_progress.user,
            notification_type=(
                Notification.NotificationType
                .STREAK_MILESTONE
            ),
            title=(
                f"{user_progress.current_streak} Day Streak!"
            ),
            message=(
                "You've solved questions "
                f"for {user_progress.current_streak} "
                "days in a row."
            ),
        )

    return freeze_used


@transaction.atomic
def record_submission_progress(submission):
    user_progress, _ = UserProgress.objects.get_or_create(
        user=submission.user,
    )

    question_progress, _ = (
        UserQuestionProgress.objects.get_or_create(
            user=submission.user,
            question=submission.question,
        )
    )

    question_progress.attempt_count += 1
    question_progress.total_tests = submission.total_tests

    question_progress.best_passed_tests = max(
        question_progress.best_passed_tests,
        submission.passed_tests,
    )

    target_xp = calculate_question_xp(
        submission.question.difficulty,
        question_progress.best_passed_tests,
        submission.total_tests,
        question_progress.attempt_count,
    )

    xp_to_award = max(
        target_xp - question_progress.xp_awarded,
        0,
    )

    first_full_solve = (
        submission.status == submission.Status.PASSED
        and question_progress.first_solved_at is None
    )
    first_try = first_full_solve and question_progress.attempt_count == 1
    events = []
    rewards = {"bonuses": []}

    # Bonus XP goes to the user's total only; question_progress.xp_awarded
    # keeps tracking question XP so later attempts award just the difference.
    if xp_to_award > 0:
        daily = daily_question()
        if first_full_solve and daily and daily.id == submission.question_id:
            rewards["bonuses"].append(
                {"label": f"Daily challenge x{DAILY_MULTIPLIER}",
                 "xp": xp_to_award * (DAILY_MULTIPLIER - 1)}
            )
            events.append("DAILY_DONE")
        if has_active_group_goal(submission.user):
            rewards["bonuses"].append(
                {"label": f"Group goal boost +{GROUP_GOAL_BOOST_PERCENT}%",
                 "xp": max(1, xp_to_award * GROUP_GOAL_BOOST_PERCENT // 100)}
            )

    bonus_xp = sum(bonus["xp"] for bonus in rewards["bonuses"])
    question_xp = xp_to_award
    xp_to_award += bonus_xp

    if xp_to_award > 0:
        old_xp = user_progress.total_xp

        user_progress.total_xp += xp_to_award
        question_progress.xp_awarded += question_xp

        new_xp = user_progress.total_xp

        old_level = level_info(old_xp)["level"]
        new_level = level_info(new_xp)["level"]

        if new_level > old_level:
            Notification.objects.create(
                recipient=submission.user,
                notification_type=(
                    Notification.NotificationType.LEVEL_UP
                ),
                title="Level Up!",
                message=(
                    f"You reached level {new_level}."
                ),
            )

    if submission.status == submission.Status.PASSED:
        runtime = submission.test_results.aggregate(
            total=Sum("execution_time_ms")
        )["total"]
        best = question_progress.best_runtime_ms
        if runtime is not None and (best is None or runtime < best):
            if best is not None:
                rewards["personal_best"] = {"runtime_ms": runtime, "previous_ms": best}
                events.append("SPEED_RECORD")
            question_progress.best_runtime_ms = runtime

    if first_try:
        events.append("PERFECT_FIRST_TRY")

    if first_full_solve:
        question_progress.first_solved_at = timezone.now()
        Notification.objects.create(
            recipient=submission.user,
            notification_type=(
                Notification.NotificationType
                .QUESTION_SOLVED
            ),
            title="Question Solved!",
            message=(
                f"You solved "
                f"{submission.question.title}. "
                f"+{xp_to_award} XP earned."
            ),
        )
        if _update_streak(user_progress):
            rewards["freeze_used"] = True
            events.append("COMEBACK")

    question_progress.save()
    user_progress.save()

    if first_full_solve:
        check_group_goals(submission.user)

    rewards["badges"] = award_badges(
        submission.user,
        user_progress,
        level_info(user_progress.total_xp)["level"],
        events,
    )
    # Saved by the caller together with xp_earned.
    submission.rewards = rewards

    return xp_to_award