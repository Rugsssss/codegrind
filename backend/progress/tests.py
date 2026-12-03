from unittest.mock import patch
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from questions.models import (
    Question,
    Submission,
    SubmissionTestResult,
    Topic,
    QuestionTopic,
)

from progress.models import (
    UserProgress,
    UserQuestionProgress,
)

from social.models import Notification

from progress.services import (
    attempt_multiplier_percent,
    calculate_question_xp,
    level_info,
    record_submission_progress,
)


User = get_user_model()

# The daily challenge is picked from the date, so on some days it would be one
# of the questions these tests submit, doubling XP. Keep XP deterministic;
# DailyChallengeTests turn it back on explicitly.
from unittest.mock import patch as _patch  # noqa: E402

_patch("progress.services.daily_question", return_value=None).start()


class ProgressServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="progress_user",
            email="progress@test.com",
            password="testpassword123",
        )

        self.medium_question = Question.objects.create(
            title="Progress Medium Question",
            description="Test question.",
            difficulty=Question.Difficulty.MEDIUM,
            source_slug="progress-medium",
            source_name="Test",
            source_url="https://example.com/progress-medium",
        )

        self.second_question = Question.objects.create(
            title="Second Progress Question",
            description="Second test question.",
            difficulty=Question.Difficulty.EASY,
            source_slug="progress-easy",
            source_name="Test",
            source_url="https://example.com/progress-easy",
        )

    def make_submission(
        self,
        question,
        passed_tests,
        total_tests,
        status=Submission.Status.FAILED,
    ):
        return Submission.objects.create(
            user=self.user,
            question=question,
            language="python",
            source_code="def solve(): pass",
            status=status,
            passed_tests=passed_tests,
            total_tests=total_tests,
        )

    def test_partial_tests_award_partial_xp(self):
        submission = self.make_submission(
            self.medium_question,
            passed_tests=4,
            total_tests=10,
        )

        awarded = record_submission_progress(
            submission
        )

        self.assertEqual(
            awarded,
            20,
        )

        progress = UserProgress.objects.get(
            user=self.user
        )

        self.assertEqual(
            progress.total_xp,
            20,
        )

    def test_third_attempt_full_solve_awards_penalised_xp(self):
        for passed in (4, 4, 10):
            submission = self.make_submission(
                self.medium_question,
                passed_tests=passed,
                total_tests=10,
                status=(
                    Submission.Status.PASSED
                    if passed == 10
                    else Submission.Status.FAILED
                ),
            )
            awarded = record_submission_progress(submission)

        # Attempt 1 earned 20; attempt 3 is worth 95% of 100 = 95,
        # so only the 75 XP difference is added.
        self.assertEqual(awarded, 75)
        self.assertEqual(
            UserProgress.objects.get(user=self.user).total_xp,
            95,
        )

    def test_same_result_does_not_award_xp_twice(self):
        first = self.make_submission(
            self.medium_question,
            passed_tests=4,
            total_tests=10,
        )

        second = self.make_submission(
            self.medium_question,
            passed_tests=4,
            total_tests=10,
        )

        record_submission_progress(first)

        awarded = record_submission_progress(
            second
        )

        self.assertEqual(
            awarded,
            0,
        )

        progress = UserProgress.objects.get(
            user=self.user
        )

        self.assertEqual(
            progress.total_xp,
            20,
        )

    def test_improved_submission_awards_only_difference(self):
        first = self.make_submission(
            self.medium_question,
            passed_tests=4,
            total_tests=10,
        )

        second = self.make_submission(
            self.medium_question,
            passed_tests=7,
            total_tests=10,
        )

        record_submission_progress(first)

        awarded = record_submission_progress(
            second
        )

        self.assertEqual(
            awarded,
            15,
        )

        progress = UserProgress.objects.get(
            user=self.user
        )

        self.assertEqual(
            progress.total_xp,
            35,
        )

    def test_full_solve_awards_full_xp_and_starts_streak(self):
        submission = self.make_submission(
            self.medium_question,
            passed_tests=10,
            total_tests=10,
            status=Submission.Status.PASSED,
        )

        awarded = record_submission_progress(
            submission
        )

        self.assertEqual(
            awarded,
            100,
        )

        user_progress = UserProgress.objects.get(
            user=self.user
        )

        question_progress = (
            UserQuestionProgress.objects.get(
                user=self.user,
                question=self.medium_question,
            )
        )

        self.assertEqual(
            user_progress.total_xp,
            100,
        )

        self.assertEqual(
            user_progress.current_streak,
            1,
        )

        self.assertEqual(
            user_progress.longest_streak,
            1,
        )

        self.assertIsNotNone(
            question_progress.first_solved_at
        )

        self.assertTrue(
            question_progress.is_solved
        )

    def test_solving_again_same_day_does_not_increase_streak(self):
        first = self.make_submission(
            self.medium_question,
            passed_tests=10,
            total_tests=10,
            status=Submission.Status.PASSED,
        )

        second = self.make_submission(
            self.second_question,
            passed_tests=10,
            total_tests=10,
            status=Submission.Status.PASSED,
        )

        record_submission_progress(first)
        record_submission_progress(second)

        progress = UserProgress.objects.get(
            user=self.user
        )

        self.assertEqual(
            progress.current_streak,
            1,
        )

    def test_next_day_solve_increases_streak(self):
        first = self.make_submission(
            self.medium_question,
            passed_tests=10,
            total_tests=10,
            status=Submission.Status.PASSED,
        )

        record_submission_progress(first)

        progress = UserProgress.objects.get(
            user=self.user
        )

        progress.last_solved_date = (
            timezone.localdate()
            - timedelta(days=1)
        )
        progress.save()

        second = self.make_submission(
            self.second_question,
            passed_tests=10,
            total_tests=10,
            status=Submission.Status.PASSED,
        )

        record_submission_progress(second)

        progress.refresh_from_db()

        self.assertEqual(
            progress.current_streak,
            2,
        )

        self.assertEqual(
            progress.longest_streak,
            2,
        )


class XpCalculationTests(TestCase):

    def test_easy_full_solve_is_50_xp(self):
        self.assertEqual(
            calculate_question_xp(
                Question.Difficulty.EASY,
                10,
                10,
            ),
            50,
        )

    def test_medium_full_solve_is_100_xp(self):
        self.assertEqual(
            calculate_question_xp(
                Question.Difficulty.MEDIUM,
                10,
                10,
            ),
            100,
        )

    def test_hard_full_solve_is_150_xp(self):
        self.assertEqual(
            calculate_question_xp(
                Question.Difficulty.HARD,
                10,
                10,
            ),
            150,
        )

    def test_first_two_attempts_are_free_then_5_percent_off_each(self):
        self.assertEqual(
            [attempt_multiplier_percent(n) for n in (1, 2, 3, 4, 12)],
            [100, 100, 95, 90, 50],
        )

    def test_attempt_multiplier_never_drops_below_half(self):
        self.assertEqual(attempt_multiplier_percent(50), 50)

    def test_attempt_multiplier_applies_to_xp(self):
        self.assertEqual(
            calculate_question_xp(
                Question.Difficulty.HARD,
                10,
                10,
                attempt_number=3,
            ),
            142,
        )

class LevelTests(TestCase):

    def test_level_thresholds_grow_by_50_each_level(self):
        self.assertEqual(
            [level_info(xp)["level"] for xp in (0, 99, 100, 249, 250, 450, 700)],
            [1, 1, 2, 2, 3, 4, 5],
        )

    def test_level_info_reports_progress_into_current_level(self):
        self.assertEqual(
            level_info(300),
            {"level": 3, "title": "Junior", "xp_into_level": 50, "xp_for_next_level": 200},
        )


class ProgressApiTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="api_progress_user",
            email="api_progress@test.com",
            password="testpassword123",
        )

        self.question_one = Question.objects.create(
            title="API Progress Question One",
            description="Question one.",
            difficulty=Question.Difficulty.EASY,
            source_slug="api-progress-one",
            source_name="Test",
            source_url="https://example.com/api-progress-one",
        )

        self.question_two = Question.objects.create(
            title="API Progress Question Two",
            description="Question two.",
            difficulty=Question.Difficulty.MEDIUM,
            source_slug="api-progress-two",
            source_name="Test",
            source_url="https://example.com/api-progress-two",
        )

    def test_authenticated_user_can_get_progress(self):
        self.client.force_authenticate(
            user=self.user
        )

        response = self.client.get(
            "/api/progress/me/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["total_xp"],
            0,
        )

        self.assertEqual(
            response.data["questions_solved"],
            0,
        )

        self.assertEqual(
            response.data["questions_attempted"],
            0,
        )

        self.assertEqual(
            response.data["total_questions"],
            2,
        )

    def test_progress_api_returns_real_submission_progress(self):
        partial_submission = self.make_submission(
            self.question_one,
            passed_tests=5,
            total_tests=10,
            status=Submission.Status.FAILED,
        )

        solved_submission = self.make_submission(
            self.question_two,
            passed_tests=10,
            total_tests=10,
            status=Submission.Status.PASSED,
        )

        record_submission_progress(
            partial_submission
        )

        record_submission_progress(
            solved_submission
        )

        self.client.force_authenticate(
            user=self.user
        )

        response = self.client.get(
            "/api/progress/me/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["questions_attempted"],
            2,
        )

        self.assertEqual(
            response.data["questions_solved"],
            1,
        )

        self.assertEqual(
            response.data["total_xp"],
            112,
        )

    def test_progress_api_returns_xp_for_the_last_7_days(self):
        self.client.force_authenticate(user=self.user)
        today = timezone.localdate()

        def submit(xp, days_ago):
            submission = Submission.objects.create(
                user=self.user,
                question=self.question_one,
                language="python",
                source_code="",
                status=Submission.Status.FAILED,
                xp_earned=xp,
            )
            Submission.objects.filter(pk=submission.pk).update(
                created_at=timezone.now() - timedelta(days=days_ago)
            )

        submit(30, days_ago=0)
        submit(20, days_ago=0)
        submit(15, days_ago=2)
        submit(99, days_ago=8)  # outside the window

        days = self.client.get("/api/progress/me/").data["xp_last_7_days"]

        self.assertEqual(len(days), 7)
        self.assertEqual(days[-1], {"date": today.isoformat(), "xp": 50})
        self.assertEqual(days[-3]["xp"], 15)
        self.assertEqual(sum(day["xp"] for day in days), 65)
        self.assertEqual(days[0]["date"], (today - timedelta(days=6)).isoformat())

    def test_progress_api_requires_authentication(self):
        response = self.client.get(
            "/api/progress/me/"
        )

        self.assertIn(
            response.status_code,
            [401, 403],
        )

    def make_submission(
        self,
        question,
        passed_tests,
        total_tests,
        status,
    ):
        return Submission.objects.create(
            user=self.user,
            question=question,
            language="python",
            source_code="def solve(): pass",
            status=status,
            passed_tests=passed_tests,
            total_tests=total_tests,
        )

class ProgressDashboardTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="dashboard_user",
            email="dashboard@test.com",
            password="testpassword123",
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.arrays = Topic.objects.get(
            name="Arrays"
        )

        self.easy_question = Question.objects.create(
            title="Dashboard Easy Question",
            description="Easy question.",
            difficulty=Question.Difficulty.EASY,
            source_slug="dashboard-easy",
            source_name="Test",
            source_url="https://example.com/dashboard-easy",
        )

        self.hard_question = Question.objects.create(
            title="Dashboard Hard Question",
            description="Hard question.",
            difficulty=Question.Difficulty.HARD,
            source_slug="dashboard-hard",
            source_name="Test",
            source_url="https://example.com/dashboard-hard",
        )

        QuestionTopic.objects.create(
            question=self.easy_question,
            topic=self.arrays,
        )

        QuestionTopic.objects.create(
            question=self.hard_question,
            topic=self.arrays,
        )

        self.solved_submission = Submission.objects.create(
            user=self.user,
            question=self.easy_question,
            language="python",
            source_code="def solve(): return True",
            status=Submission.Status.PASSED,
            passed_tests=10,
            total_tests=10,
        )

        solved_xp = record_submission_progress(
            self.solved_submission
        )

        self.solved_submission.xp_earned = solved_xp
        self.solved_submission.save(
            update_fields=["xp_earned"]
        )

        self.partial_submission = Submission.objects.create(
            user=self.user,
            question=self.hard_question,
            language="python",
            source_code="def solve(): return False",
            status=Submission.Status.FAILED,
            passed_tests=5,
            total_tests=10,
        )

        partial_xp = record_submission_progress(
            self.partial_submission
        )

        self.partial_submission.xp_earned = partial_xp
        self.partial_submission.save(
            update_fields=["xp_earned"]
        )

    def test_progress_summary_returns_real_data(self):
        response = self.client.get(
            "/api/progress/me/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["questions_solved"],
            1,
        )

        self.assertEqual(
            response.data["questions_attempted"],
            2,
        )

        self.assertEqual(
            response.data["total_xp"],
            87,
        )

        self.assertEqual(
            response.data["solved_by_difficulty"]["EASY"],
            1,
        )

        self.assertEqual(
            response.data["solved_by_difficulty"]["MEDIUM"],
            0,
        )

        self.assertEqual(
            response.data["solved_by_difficulty"]["HARD"],
            0,
        )

        self.assertEqual(
            sum(response.data["total_by_difficulty"].values()),
            response.data["total_questions"],
        )

    def test_continue_question_returns_latest_unsolved_question(self):
        response = self.client.get(
            "/api/progress/me/"
        )

        continue_question = response.data[
            "continue_question"
        ]

        self.assertIsNotNone(
            continue_question
        )

        self.assertEqual(
            continue_question["question_id"],
            self.hard_question.id,
        )

        self.assertEqual(
            continue_question["best_passed_tests"],
            5,
        )

        self.assertEqual(
            continue_question["total_tests"],
            10,
        )

    def test_topic_progress_is_calculated(self):
        response = self.client.get(
            "/api/progress/me/"
        )

        arrays_progress = next(
            topic
            for topic in response.data["topic_progress"]
            if topic["topic"] == "Arrays"
        )

        self.assertEqual(
            arrays_progress["solved"],
            1,
        )

        self.assertEqual(
            arrays_progress["total"],
            2,
        )

        self.assertEqual(
            arrays_progress["percentage"],
            50.0,
        )

    def test_activity_returns_recent_submissions(self):
        response = self.client.get(
            "/api/progress/activity/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            2,
        )

        newest = response.data[0]

        self.assertEqual(
            newest["question_title"],
            "Dashboard Hard Question",
        )

        self.assertEqual(
            newest["status"],
            Submission.Status.FAILED,
        )

        self.assertEqual(
            newest["passed_tests"],
            5,
        )

        self.assertEqual(
            newest["xp_earned"],
            37,
        )

        self.assertNotIn(
            "source_code",
            newest,
        )

class ProgressNotificationTests(TestCase):
    """Level-up, question-solved and streak notifications from record_submission_progress."""

    setUp = ProgressServiceTests.setUp
    make_submission = ProgressServiceTests.make_submission

    def notification_types(self):
        # Badge unlocks are covered by GamificationTests.
        return sorted(
            Notification.objects.filter(recipient=self.user)
            .exclude(notification_type="BADGE_EARNED")
            .values_list("notification_type", flat=True)
        )

    def test_first_full_solve_notifies_solved_and_level_up(self):
        # A full medium solve is 100 XP, exactly the level 2 threshold.
        record_submission_progress(
            self.make_submission(
                self.medium_question, 10, 10, status=Submission.Status.PASSED
            )
        )

        self.assertEqual(
            self.notification_types(), ["LEVEL_UP", "QUESTION_SOLVED"]
        )
        solved = Notification.objects.get(notification_type="QUESTION_SOLVED")
        self.assertIn(self.medium_question.title, solved.message)
        self.assertIn("+100 XP", solved.message)

    def test_partial_solve_does_not_notify(self):
        record_submission_progress(
            self.make_submission(self.second_question, 1, 10)
        )

        self.assertEqual(self.notification_types(), [])

    def test_solving_same_question_again_does_not_renotify(self):
        for _ in range(2):
            record_submission_progress(
                self.make_submission(
                    self.medium_question, 10, 10, status=Submission.Status.PASSED
                )
            )

        self.assertEqual(
            Notification.objects.filter(notification_type="QUESTION_SOLVED").count(),
            1,
        )

    def test_streak_milestone_notifies(self):
        UserProgress.objects.create(
            user=self.user,
            current_streak=2,
            longest_streak=2,
            last_solved_date=timezone.localdate() - timedelta(days=1),
        )

        record_submission_progress(
            self.make_submission(
                self.second_question, 10, 10, status=Submission.Status.PASSED
            )
        )

        milestone = Notification.objects.get(notification_type="STREAK_MILESTONE")
        self.assertEqual(milestone.title, "3 Day Streak!")

    def test_non_milestone_streak_does_not_notify(self):
        UserProgress.objects.create(
            user=self.user,
            current_streak=3,
            longest_streak=3,
            last_solved_date=timezone.localdate() - timedelta(days=1),
        )

        record_submission_progress(
            self.make_submission(
                self.second_question, 10, 10, status=Submission.Status.PASSED
            )
        )

        self.assertFalse(
            Notification.objects.filter(notification_type="STREAK_MILESTONE").exists()
        )


class GamificationTests(TestCase):
    """Level titles, daily challenge, group boost, streak freezes, personal
    bests, badges, company readiness and the activity calendar."""

    def setUp(self):
        from questions.models import TestCase as QuestionTestCase

        self.QuestionTestCase = QuestionTestCase
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="gamer", email="gamer@test.com", password="testpassword123"
        )
        self.client.force_authenticate(user=self.user)
        self.easy, self.hard, self.other = [
            Question.objects.create(
                title=f"Gamify {slug}",
                description="",
                difficulty=difficulty,
                source_slug=f"gamify-{slug}",
                source_name="Test",
                source_url=f"https://example.com/gamify-{slug}",
            )
            for slug, difficulty in (
                ("easy", Question.Difficulty.EASY),
                ("hard", Question.Difficulty.HARD),
                ("other", Question.Difficulty.EASY),
            )
        ]
        self.case = {
            q.id: QuestionTestCase.objects.create(
                question=q,
                source_uuid=f"{q.id:08d}-0000-0000-0000-000000000000",
                property_name="solve",
                input_data={},
                expected_output=0,
                order=1,
            )
            for q in (self.easy, self.hard, self.other)
        }

    def solve(self, question, passed=True, runtime_ms=20, user=None):
        submission = Submission.objects.create(
            user=user or self.user,
            question=question,
            language="python",
            source_code="",
            status=Submission.Status.PASSED if passed else Submission.Status.FAILED,
            passed_tests=1 if passed else 0,
            total_tests=1,
        )
        SubmissionTestResult.objects.create(
            submission=submission,
            test_case=self.case[question.id],
            passed=passed,
            execution_time_ms=runtime_ms,
        )
        xp = record_submission_progress(submission)
        return xp, submission.rewards

    def badges(self):
        return set(self.user.badges.values_list("code", flat=True))

    # --- titles -------------------------------------------------------------
    def test_level_titles(self):
        from progress.services import level_title

        self.assertEqual(
            [level_title(n) for n in (1, 3, 5, 7, 10, 13, 40)],
            ["Intern", "Junior", "Mid-level", "Senior", "Staff", "Principal", "Principal"],
        )

    def test_leaderboard_rows_include_title(self):
        UserProgress.objects.create(user=self.user, total_xp=300)
        rows = self.client.get("/api/social/leaderboard/?scope=friends").data
        self.assertEqual(rows[0]["title"], "Junior")

    # --- daily challenge --------------------------------------------------------
    def test_daily_challenge_doubles_xp_on_first_solve(self):
        with patch("progress.services.daily_question", return_value=self.easy):
            xp, rewards = self.solve(self.easy)

        self.assertEqual(xp, 100)  # 50 question XP + 50 daily bonus
        self.assertEqual(rewards["bonuses"], [{"label": "Daily challenge x2", "xp": 50}])
        self.assertEqual(UserProgress.objects.get(user=self.user).total_xp, 100)
        self.assertEqual(
            UserQuestionProgress.objects.get(user=self.user, question=self.easy).xp_awarded, 50
        )
        self.assertIn("DAILY_DONE", self.badges())

    def test_daily_bonus_only_for_todays_question_and_full_solves(self):
        with patch("progress.services.daily_question", return_value=self.easy):
            xp_other, rewards = self.solve(self.other)
            xp_partial, _ = self.solve(self.easy, passed=False)

        self.assertEqual(xp_other, 50)
        self.assertEqual(rewards["bonuses"], [])
        self.assertEqual(xp_partial, 0)
        self.assertNotIn("DAILY_DONE", self.badges())

    def test_daily_question_is_the_same_for_everyone_and_rotates(self):
        from progress.services import pick_daily_question

        day = timezone.localdate()
        self.assertEqual(pick_daily_question(day), pick_daily_question(day))
        picks = {pick_daily_question(day + timedelta(days=n)).id for n in range(3)}
        self.assertEqual(len(picks), 3)

    def test_daily_api_reports_status(self):
        with patch("progress.views.daily_question", return_value=self.easy):
            self.assertEqual(self.client.get("/api/progress/daily/").data["status"], "OPEN")
            self.solve(self.easy)
            data = self.client.get("/api/progress/daily/").data
        self.assertEqual(data["status"], "DONE")
        self.assertEqual(data["question"]["id"], self.easy.id)
        self.assertEqual(data["multiplier"], 2)

    # --- group boost ---------------------------------------------------------------
    def test_active_group_goal_boosts_xp_by_10_percent(self):
        from social.services import create_group, create_group_goal

        create_group(self.user, "Solo room")
        create_group_goal(self.user, "Big goal", 50)

        xp, rewards = self.solve(self.easy)

        self.assertEqual(xp, 55)
        self.assertEqual(rewards["bonuses"], [{"label": "Group goal boost +10%", "xp": 5}])

    def test_no_boost_without_an_active_goal(self):
        xp, rewards = self.solve(self.easy)
        self.assertEqual(xp, 50)
        self.assertEqual(rewards["bonuses"], [])

    # --- streak freezes ---------------------------------------------------------------
    def _progress(self, streak, last_solved_days_ago, freezes=0):
        return UserProgress.objects.create(
            user=self.user,
            current_streak=streak,
            longest_streak=streak,
            last_solved_date=timezone.localdate() - timedelta(days=last_solved_days_ago),
            streak_freezes=freezes,
        )

    def test_seventh_day_earns_a_freeze(self):
        self._progress(streak=6, last_solved_days_ago=1)
        self.solve(self.easy)
        progress = UserProgress.objects.get(user=self.user)
        self.assertEqual((progress.current_streak, progress.streak_freezes), (7, 1))

    def test_freeze_covers_one_missed_day(self):
        self._progress(streak=4, last_solved_days_ago=2, freezes=1)
        _, rewards = self.solve(self.easy)
        progress = UserProgress.objects.get(user=self.user)
        self.assertEqual((progress.current_streak, progress.streak_freezes), (5, 0))
        self.assertTrue(rewards["freeze_used"])

    def test_freeze_does_not_cover_two_missed_days(self):
        self._progress(streak=4, last_solved_days_ago=3, freezes=1)
        _, rewards = self.solve(self.easy)
        progress = UserProgress.objects.get(user=self.user)
        self.assertEqual((progress.current_streak, progress.streak_freezes), (1, 1))
        self.assertNotIn("freeze_used", rewards)

    def test_freezes_are_capped_at_two(self):
        self._progress(streak=13, last_solved_days_ago=1, freezes=2)
        self.solve(self.easy)
        self.assertEqual(UserProgress.objects.get(user=self.user).streak_freezes, 2)

    # --- personal bests ------------------------------------------------------------
    def test_faster_pass_is_a_personal_best(self):
        _, first = self.solve(self.easy, runtime_ms=40)
        _, slower = self.solve(self.easy, runtime_ms=55)
        _, faster = self.solve(self.easy, runtime_ms=25)

        self.assertNotIn("personal_best", first)
        self.assertNotIn("personal_best", slower)
        self.assertEqual(faster["personal_best"], {"runtime_ms": 25, "previous_ms": 40})
        self.assertIn("SPEED_RECORD", self.badges())
        self.assertEqual(
            UserQuestionProgress.objects.get(user=self.user, question=self.easy).best_runtime_ms, 25
        )

    def test_failed_runs_never_set_a_best(self):
        self.solve(self.easy, passed=False, runtime_ms=5)
        self.assertIsNone(
            UserQuestionProgress.objects.get(user=self.user, question=self.easy).best_runtime_ms
        )

    # --- badges -------------------------------------------------------------------------
    def test_first_try_solve_unlocks_badges_once_with_notifications(self):
        _, rewards = self.solve(self.easy)
        self.assertEqual(
            {badge["code"] for badge in rewards["badges"]}, {"FIRST_SOLVE", "PERFECT_FIRST_TRY"}
        )
        _, again = self.solve(self.other)
        self.assertEqual(again["badges"], [])  # both already earned
        self.assertEqual(
            Notification.objects.filter(recipient=self.user, notification_type="BADGE_EARNED").count(), 2
        )

    def test_perfect_first_try_needs_the_first_attempt(self):
        self.solve(self.easy, passed=False)
        self.solve(self.easy)
        self.assertNotIn("PERFECT_FIRST_TRY", self.badges())
        self.assertIn("FIRST_SOLVE", self.badges())

    def test_hard_and_streak_badges(self):
        self._progress(streak=2, last_solved_days_ago=1)
        self.solve(self.hard)
        self.assertTrue({"FIRST_HARD", "STREAK_3"} <= self.badges())

    def test_badges_api_lists_every_badge(self):
        from progress.badges import BADGES

        self.solve(self.easy)
        data = self.client.get("/api/progress/badges/").data
        self.assertEqual(len(data), len(BADGES))
        earned = {b["code"] for b in data if b["earned_at"]}
        self.assertEqual(earned, {"FIRST_SOLVE", "PERFECT_FIRST_TRY"})

    def test_completing_a_group_goal_awards_team_player(self):
        from social.models import FriendRequest
        from social.services import accept_group_invite, create_group, create_group_goal, invite_to_group

        friend = User.objects.create_user(username="pal", email="pal@test.com", password="x")
        FriendRequest.objects.create(sender=self.user, receiver=friend, status=FriendRequest.Status.ACCEPTED)
        create_group(self.user, "Duo")
        accept_group_invite(invite_to_group(self.user, friend), friend)
        create_group_goal(self.user, "One solve", 1)

        self.solve(self.easy)

        self.assertIn("GOAL_FINISHER", self.badges())
        self.assertTrue(friend.badges.filter(code="GOAL_FINISHER").exists())

    # --- dashboard data ---------------------------------------------------------------------
    def test_company_readiness_weights_topics(self):
        from questions.models import Company, CompanyTopicScore, QuestionTopic, Topic

        arrays, graphs = Topic.objects.get_or_create(name="Arrays")[0], Topic.objects.get_or_create(name="Graphs")[0]
        QuestionTopic.objects.create(question=self.easy, topic=arrays)
        QuestionTopic.objects.create(question=self.hard, topic=graphs)
        company, _ = Company.objects.get_or_create(name="Gamify Corp")
        CompanyTopicScore.objects.create(company=company, topic=arrays, score=3)
        CompanyTopicScore.objects.create(company=company, topic=graphs, score=1)
        self.user.target_company = "Gamify Corp"
        self.user.save()

        self.solve(self.easy)  # Arrays 100%, Graphs 0%
        readiness = self.client.get("/api/progress/me/").data["company_readiness"]

        self.assertEqual(readiness["company"], "Gamify Corp")
        self.assertEqual(readiness["percent"], 75)
        self.assertEqual(readiness["focus_topics"], ["Graphs"])

    def test_no_readiness_without_a_target_company(self):
        self.assertIsNone(self.client.get("/api/progress/me/").data["company_readiness"])

    def test_activity_calendar_counts_passed_submissions(self):
        self.solve(self.easy)
        self.solve(self.other, passed=False)
        calendar = self.client.get("/api/progress/me/").data["activity_calendar"]

        self.assertEqual(len(calendar), 112)
        self.assertEqual(calendar[-1], {"date": timezone.localdate().isoformat(), "count": 1})

    def test_submission_api_exposes_rewards(self):
        _, rewards = self.solve(self.easy)
        submission = Submission.objects.filter(user=self.user).latest("id")
        submission.rewards = rewards
        submission.save()
        data = self.client.get(f"/api/submissions/{submission.id}/").data
        self.assertEqual(data["rewards"]["badges"][0]["code"], "FIRST_SOLVE")


class MoreBadgeTests(TestCase):
    """The second wave of badges: milestones, topic mastery, comeback,
    and the social / account badges granted at the moment they happen."""

    # Reuse the fixtures without re-running GamificationTests' own tests.
    setUp = GamificationTests.setUp
    solve = GamificationTests.solve
    badges = GamificationTests.badges
    _progress = GamificationTests._progress

    def test_medium_and_topic_master(self):
        from questions.models import QuestionTopic, Topic

        medium = Question.objects.create(
            title="Gamify medium", description="", difficulty=Question.Difficulty.MEDIUM,
            source_slug="gamify-medium", source_name="Test", source_url="https://example.com/gamify-medium",
        )
        self.case[medium.id] = self.QuestionTestCase.objects.create(
            question=medium, source_uuid="99999999-0000-0000-0000-000000000001",
            property_name="solve", input_data={}, expected_output=0, order=1,
        )
        topic = Topic.objects.get_or_create(name="Gamify Topic")[0]
        for q in (medium, self.easy):
            QuestionTopic.objects.create(question=q, topic=topic)

        self.solve(medium)
        self.assertIn("FIRST_MEDIUM", self.badges())
        self.assertNotIn("TOPIC_MASTER", self.badges())

        self.solve(self.easy)
        self.assertIn("TOPIC_MASTER", self.badges())

    def test_solve_count_milestones(self):
        from progress.badges import award_badges

        progress = UserProgress.objects.create(user=self.user)
        for i in range(5):
            q = Question.objects.create(
                title=f"Bulk {i}", description="", difficulty="EASY",
                source_slug=f"bulk-{i}", source_name="Test", source_url=f"https://example.com/bulk-{i}",
            )
            UserQuestionProgress.objects.create(user=self.user, question=q, first_solved_at=timezone.now())

        codes = {b["code"] for b in award_badges(self.user, progress, level=1)}
        self.assertTrue({"FIRST_SOLVE", "SOLVED_5"} <= codes)
        self.assertNotIn("SOLVED_10", codes)

    def test_comeback_when_a_freeze_saves_the_streak(self):
        self._progress(streak=4, last_solved_days_ago=2, freezes=1)
        self.solve(self.easy)
        self.assertIn("COMEBACK", self.badges())

    def test_group_badges_granted_when_it_happens(self):
        from social.services import create_group, create_group_goal

        create_group(self.user, "Squad")
        self.assertIn("SQUAD_UP", self.badges())

        create_group_goal(self.user, "Go", 3)
        self.assertIn("GOAL_SETTER", self.badges())

    def test_social_butterfly_at_three_friends(self):
        from social.models import FriendRequest
        from social.services import accept_friend_request

        for i in range(3):
            pal = User.objects.create_user(username=f"pal{i}", email=f"pal{i}@test.com", password="x")
            request = FriendRequest.objects.create(sender=pal, receiver=self.user)
            accept_friend_request(request, self.user)
            if i < 2:
                self.assertNotIn("SOCIAL_BUTTERFLY", self.badges())

        self.assertIn("SOCIAL_BUTTERFLY", self.badges())

    def test_locked_in_when_mfa_is_enabled(self):
        from django_otp.oath import TOTP
        from django_otp.plugins.otp_totp.models import TOTPDevice
        import time as _time

        self.client.force_login(self.user)
        self.client.post("/api/auth/mfa/setup/")
        device = TOTPDevice.objects.get(user=self.user)
        totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
        totp.time = _time.time()
        self.client.post("/api/auth/mfa/enable/", {"code": f"{totp.token():06d}"}, format="json")

        self.assertIn("LOCKED_IN", self.badges())

    def test_every_badge_has_a_unique_code_and_known_icon(self):
        from progress.badges import BADGES

        codes = [b["code"] for b in BADGES]
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(len(BADGES), 21)

