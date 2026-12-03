from datetime import timedelta
from unittest.mock import MagicMock, patch

import requests

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from django.utils import timezone

from progress.models import UserQuestionProgress

from questions import judge0
from questions.resources import topic_resources
from questions.execution import build_harness, run_test_cases, sample_test_cases, snake_case
from questions.models import (
    Company,
    CompanyTopicScore,
    Question,
    QuestionTopic,
    Submission,
    SubmissionTestResult,
    TestCase as QuestionTestCase,
    Topic,
    TopicResourceCache,
)


def _fake_run_test_cases(test_cases):
    """Grades against test_case.expected_output as if every case's function
    just returned input_data['value'] — avoids a real Judge0 call in tests."""
    graded = []
    for tc in test_cases:
        value = tc.input_data.get("value")
        passed = value == tc.expected_output
        graded.append(
            {
                "test_case": tc,
                "passed": passed,
                "actual_output": value,
                "error_message": None,
                "time_ms": 5,
            }
        )
    return graded


User = get_user_model()

# The daily challenge is picked from the date, so on some days it would be one
# of the questions these tests submit, doubling XP. Keep XP deterministic;
# DailyChallengeTests turn it back on explicitly.
from unittest.mock import patch as _patch  # noqa: E402

_patch("progress.services.daily_question", return_value=None).start()


class QuestionApiTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="kyle_test",
            email="kyle@test.com",
            password="testpassword123",
            target_company="Google",
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.google = Company.objects.get(
            name="Google"
        )

        self.arrays, _ = Topic.objects.get_or_create(
            name="Arrays"
        )

        self.searching = Topic.objects.get(
            name="Searching"
        )

        CompanyTopicScore.objects.create(
            company=self.google,
            topic=self.arrays,
            score="10.00",
        )

        CompanyTopicScore.objects.create(
            company=self.google,
            topic=self.searching,
            score="2.10",
        )

        self.binary_search = Question.objects.create(
            title="Test Binary Search",
            description="Test binary search problem.",
            difficulty="EASY",
            source_slug="test-binary-search",
            source_name="Test",
            source_url="https://example.com/binary-search",
        )

        QuestionTopic.objects.create(
            question=self.binary_search,
            topic=self.arrays,
        )

        QuestionTopic.objects.create(
            question=self.binary_search,
            topic=self.searching,
        )

        self.array_question = Question.objects.create(
            title="Test Array Question",
            description="Test array problem.",
            difficulty="EASY",
            source_slug="test-array",
            source_name="Test",
            source_url="https://example.com/array",
        )

        QuestionTopic.objects.create(
            question=self.array_question,
            topic=self.arrays,
        )

    def test_question_list_returns_questions(self):
        response = self.client.get(
            "/api/questions/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            2,
        )

    def test_question_detail_returns_question(self):
        response = self.client.get(
            f"/api/questions/{self.binary_search.id}/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["title"],
            "Test Binary Search",
        )

        self.assertEqual(
            set(response.data["topics"]),
            {"Arrays", "Searching"},
        )

        self.assertFalse(
            response.data["is_solved"],
        )

        self.assertEqual(
            response.data["top_companies"],
            ["Google"],
        )

    def test_is_solved_true_after_a_passed_submission(self):
        Submission.objects.create(
            user=self.user,
            question=self.binary_search,
            language="python",
            source_code="def find(array, value): return 0",
            status=Submission.Status.PASSED,
            total_tests=1,
            passed_tests=1,
        )

        response = self.client.get(
            f"/api/questions/{self.binary_search.id}/"
        )

        self.assertTrue(
            response.data["is_solved"],
        )

    def test_top_companies_ranks_by_summed_topic_score(self):
        response = self.client.get(
            f"/api/questions/{self.array_question.id}/"
        )

        # array_question is tagged Arrays only (score 10.00), so it should
        # still surface Google even without the Searching topic.
        self.assertEqual(
            response.data["top_companies"],
            ["Google"],
        )

    def test_recommendations_use_company_topic_scores(self):
        response = self.client.get(
            "/api/questions/recommendations/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data[0]["title"],
            "Test Binary Search",
        )

        self.assertEqual(
            response.data[0]["recommendation_score"],
            "12.10",
        )

        self.assertEqual(
            response.data[1]["title"],
            "Test Array Question",
        )

        self.assertEqual(
            response.data[1]["recommendation_score"],
            "10.00",
        )

    def test_company_filter_ranks_by_score_alongside_other_filters(self):
        response = self.client.get(
            "/api/questions/?company=google&topic=Arrays"
        )

        self.assertEqual(
            [(q["title"], q["recommendation_score"]) for q in response.data],
            [
                ("Test Binary Search", "12.10"),
                ("Test Array Question", "10.00"),
            ],
        )
        self.assertEqual(response.data[0]["max_xp"], 50)

    def test_company_filter_excludes_unscored_companies(self):
        response = self.client.get(
            "/api/questions/?company=Meta"
        )

        self.assertEqual(response.data, [])

class QuestionFilteringTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="filter_user",
            email="filter@test.com",
            password="testpassword123",
        )

        self.client.force_authenticate(
            user=self.user
        )

        self.arrays, _ = Topic.objects.get_or_create(
            name="Arrays"
        )

        self.graphs, _ = Topic.objects.get_or_create(
            name="Graphs"
        )

        self.easy_question = Question.objects.create(
            title="Binary Search Example",
            description="Search through an array.",
            difficulty=Question.Difficulty.EASY,
            source_slug="filter-easy",
            source_name="Test",
            source_url="https://example.com/filter-easy",
        )

        self.hard_question = Question.objects.create(
            title="Graph Traversal Example",
            description="Traverse a graph.",
            difficulty=Question.Difficulty.HARD,
            source_slug="filter-hard",
            source_name="Test",
            source_url="https://example.com/filter-hard",
        )

        QuestionTopic.objects.create(
            question=self.easy_question,
            topic=self.arrays,
        )

        QuestionTopic.objects.create(
            question=self.hard_question,
            topic=self.graphs,
        )

    def test_filter_by_difficulty(self):
        response = self.client.get(
            "/api/questions/?difficulty=EASY"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

        self.assertEqual(
            response.data[0]["title"],
            "Binary Search Example",
        )

    def test_filter_by_topic(self):
        response = self.client.get(
            "/api/questions/?topic=Graphs"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

        self.assertEqual(
            response.data[0]["title"],
            "Graph Traversal Example",
        )

    def test_search_questions(self):
        response = self.client.get(
            "/api/questions/?search=binary"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

        self.assertEqual(
            response.data[0]["title"],
            "Binary Search Example",
        )

    def test_combined_filters(self):
        response = self.client.get(
            "/api/questions/?difficulty=HARD&topic=Graphs"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

        self.assertEqual(
            response.data[0]["title"],
            "Graph Traversal Example",
        )

    def test_invalid_difficulty_returns_400(self):
        response = self.client.get(
            "/api/questions/?difficulty=IMPOSSIBLE"
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_filter_solved_questions(self):
        UserQuestionProgress.objects.create(
            user=self.user,
            question=self.easy_question,
            best_passed_tests=10,
            total_tests=10,
            xp_awarded=50,
            first_solved_at=timezone.now(),
        )

        response = self.client.get(
            "/api/questions/?solved=true"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        titles = [
            question["title"]
            for question in response.data
        ]

        self.assertIn(
            "Binary Search Example",
            titles,
        )

        self.assertNotIn(
            "Graph Traversal Example",
            titles,
        )

class SubmissionApiTests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="submission_user",
            email="submission@test.com",
            password="testpassword123",
        )

        self.other_user = User.objects.create_user(
            username="other_user",
            email="other@test.com",
            password="testpassword123",
        )

        self.question = Question.objects.create(
            title="Submission Test Question",
            description="Test question.",
            difficulty="EASY",
            source_slug="submission-test",
            source_name="Test",
            source_url="https://example.com/submission-test",
        )

        self.test_case_1 = QuestionTestCase.objects.create(
            question=self.question,
            source_uuid="11111111-1111-1111-1111-111111111111",
            description="First test",
            property_name="solve",
            input_data={
                "value": 1,
            },
            expected_output=1,
            order=1,
            is_hidden=True,
        )

        self.test_case_2 = QuestionTestCase.objects.create(
            question=self.question,
            source_uuid="22222222-2222-2222-2222-222222222222",
            description="Second test",
            property_name="solve",
            input_data={
                "value": 2,
            },
            expected_output=2,
            order=2,
            is_hidden=True,
        )

        self.client.force_authenticate(
            user=self.user
        )

    @patch(
        "questions.views.run_test_cases",
        side_effect=lambda language, source_code, test_cases: _fake_run_test_cases(test_cases),
    )
    def test_create_submission(self, mock_run):
        response = self.client.post(
            f"/api/questions/{self.question.id}/submissions/",
            {
                "language": "python",
                "source_code": (
                    "def solve(value):\n"
                    "    return value"
                ),
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
        )

        self.assertEqual(
            Submission.objects.count(),
            1,
        )

        submission = Submission.objects.first()
        self.assertEqual(
            submission.xp_earned,
            50,
        )
        
        self.assertEqual(
            response.data["xp_earned"],
            50,
        )

        self.assertEqual(
            submission.user,
            self.user,
        )

        self.assertEqual(
            submission.question,
            self.question,
        )

        self.assertEqual(
            submission.status,
            Submission.Status.PASSED,
        )

        self.assertEqual(
            submission.passed_tests,
            2,
        )

        self.assertEqual(
            submission.total_tests,
            2,
        )

        self.assertEqual(
            submission.test_results.count(),
            2,
        )

    @patch("questions.views.run_test_cases")
    def test_unsupported_language_is_rejected(self, mock_run):
        response = self.client.post(
            f"/api/questions/{self.question.id}/submissions/",
            {
                "language": "cobol",
                "source_code": "irrelevant",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertEqual(
            Submission.objects.count(),
            0,
        )

        mock_run.assert_not_called()

    @patch(
        "questions.views.run_test_cases",
        side_effect=lambda language, source_code, test_cases: _fake_run_test_cases(test_cases),
    )
    def test_run_view_grades_sample_cases_without_saving(self, mock_run):
        self.test_case_1.is_hidden = False
        self.test_case_1.save()

        response = self.client.post(
            f"/api/questions/{self.question.id}/run/",
            {
                "language": "python",
                "source_code": "def solve(value):\n    return value",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertTrue(response.data[0]["passed"])
        self.assertEqual(Submission.objects.count(), 0)

    def test_submission_detail_returns_own_submission(self):
        submission = Submission.objects.create(
            user=self.user,
            question=self.question,
            language="python",
            source_code="def solve(value): return value",
            total_tests=2,
        )

        response = self.client.get(
            f"/api/submissions/{submission.id}/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            response.data["id"],
            submission.id,
        )

        self.assertEqual(
            response.data["status"],
            "PENDING",
        )

        self.assertEqual(
            response.data["total_tests"],
            2,
        )

    def test_is_first_solve_only_for_first_passed_submission(self):
        first, second = (
            Submission.objects.create(
                user=self.user,
                question=self.question,
                language="python",
                source_code="def solve(value): return value",
                status=Submission.Status.PASSED,
                passed_tests=2,
                total_tests=2,
            )
            for _ in range(2)
        )

        first_data = self.client.get(f"/api/submissions/{first.id}/").data
        self.assertTrue(first_data["is_first_solve"])
        self.assertIsNone(first_data["previous_xp_value"])

        repeat = self.client.get(f"/api/submissions/{second.id}/").data
        self.assertFalse(repeat["is_first_solve"])
        # A repeat solve awards nothing but still reports what it's worth.
        self.assertEqual(repeat["xp_earned"], 0)
        self.assertEqual(repeat["xp_value"], 50)
        self.assertEqual(repeat["previous_xp_value"], 50)

    def test_submission_list_returns_only_own_submissions_newest_first(self):
        older, newer = (
            Submission.objects.create(
                user=self.user,
                question=self.question,
                language="python",
                source_code="def solve(value): return value",
            )
            for _ in range(2)
        )
        Submission.objects.create(
            user=self.other_user,
            question=self.question,
            language="python",
            source_code="def solve(value): return value",
        )

        response = self.client.get(
            f"/api/questions/{self.question.id}/submissions/"
        )

        self.assertEqual(
            [s["id"] for s in response.data],
            [newer.id, older.id],
        )

    def test_user_cannot_access_another_users_submission(self):
        submission = Submission.objects.create(
            user=self.other_user,
            question=self.question,
            language="python",
            source_code="def solve(value): return value",
            total_tests=2,
        )

        response = self.client.get(
            f"/api/submissions/{submission.id}/"
        )

        self.assertEqual(
            response.status_code,
            404,
        )

    @patch(
        "questions.views.run_test_cases",
        side_effect=lambda language, source_code, test_cases: _fake_run_test_cases(test_cases),
    )
    def test_client_cannot_set_grading_fields(self, mock_run):
        response = self.client.post(
            f"/api/questions/{self.question.id}/submissions/",
            {
                "language": "python",
                "source_code": (
                    "def solve(value):\n"
                    "    return value"
                ),
                "status": "ERROR",
                "passed_tests": 999,
                "total_tests": 999,
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
        )

        submission = Submission.objects.get(
            id=response.data["id"]
        )

        # Real grading ran (status PASSED, not the client's forced ERROR)
        # and total_tests came from the question, not the client's 999.
        self.assertEqual(
            submission.status,
            Submission.Status.PASSED,
        )

        self.assertEqual(
            submission.passed_tests,
            2,
        )

        self.assertEqual(
            submission.total_tests,
            2,
        )


def _judge0_result(status="Accepted", stdout="", stderr=None, time="0.02"):
    import base64

    return {
        "status": {"id": 3, "description": status},
        "stdout": base64.b64encode(stdout.encode()).decode() if stdout else None,
        "stderr": base64.b64encode(stderr.encode()).decode() if stderr else None,
        "compile_output": None,
        "time": time,
        "memory": 4000,
    }


class ExecutionTests(TestCase):
    def test_snake_case_converts_camel_case_property_names(self):
        self.assertEqual(snake_case("find"), "find")
        self.assertEqual(snake_case("isLeapYear"), "is_leap_year")

    def test_build_harness_calls_snake_cased_function(self):
        harness = build_harness("def isLeapYear(year):\n    return True", "isLeapYear")
        self.assertIn("is_leap_year(**_input)", harness)

    @patch("questions.execution.judge0.run_batch")
    def test_run_test_cases_marks_correct_output_as_passed(self, mock_run_batch):
        question = Question.objects.create(
            title="Harness Test",
            description="",
            difficulty="EASY",
            source_slug="harness-test",
            source_name="Test",
            source_url="https://example.com/harness-test",
        )
        test_case = QuestionTestCase.objects.create(
            question=question,
            source_uuid="33333333-3333-3333-3333-333333333333",
            property_name="find",
            input_data={"array": [1, 3, 4], "value": 3},
            expected_output=1,
            order=1,
            is_hidden=True,
        )
        mock_run_batch.return_value = [_judge0_result(stdout='{"ok": true, "value": 1}\n')]

        graded = run_test_cases("python", "def find(array, value):\n    return array.index(value)", [test_case])

        self.assertEqual(len(graded), 1)
        self.assertTrue(graded[0]["passed"])
        self.assertEqual(graded[0]["actual_output"], 1)

    @patch("questions.execution.judge0.run_batch")
    def test_run_test_cases_treats_expected_error_as_needing_an_exception(self, mock_run_batch):
        question = Question.objects.create(
            title="Harness Error Test",
            description="",
            difficulty="EASY",
            source_slug="harness-error-test",
            source_name="Test",
            source_url="https://example.com/harness-error-test",
        )
        test_case = QuestionTestCase.objects.create(
            question=question,
            source_uuid="44444444-4444-4444-4444-444444444444",
            property_name="find",
            input_data={"array": [], "value": 3},
            expected_output={"error": "value not in array"},
            order=1,
            is_hidden=True,
        )

        # Case A: user code raised the expected error message, should pass.
        mock_run_batch.return_value = [
            _judge0_result(
                stdout='{"ok": false, "error": "ValueError: value not in array", "message": "value not in array"}\n'
            )
        ]
        graded = run_test_cases("python", "def find(array, value):\n    raise ValueError('value not in array')", [test_case])
        self.assertTrue(graded[0]["passed"])

        # Case A2: user code raised, but a different error, should fail.
        mock_run_batch.return_value = [
            _judge0_result(stdout='{"ok": false, "error": "ValueError: not found", "message": "not found"}\n')
        ]
        graded = run_test_cases("python", "def find(array, value):\n    raise ValueError('not found')", [test_case])
        self.assertFalse(graded[0]["passed"])

        # Case B: user code returned a value instead of raising — should fail.
        mock_run_batch.return_value = [_judge0_result(stdout='{"ok": true, "value": -1}\n')]
        graded = run_test_cases("python", "def find(array, value):\n    return -1", [test_case])
        self.assertFalse(graded[0]["passed"])




class HiddenTestCasePrivacyTests(TestCase):
    """Hidden (grading) test cases never reveal their inputs or expected output."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="privacy_user", email="privacy@test.com", password="testpassword123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.question = Question.objects.create(
            title="Privacy Question",
            description="",
            difficulty="EASY",
            source_slug="privacy",
            source_name="Test",
            source_url="https://example.com/privacy",
        )
        self.public = QuestionTestCase.objects.create(
            question=self.question,
            source_uuid="55555555-5555-5555-5555-555555555555",
            description="public sample",
            property_name="solve",
            input_data={"value": 1},
            expected_output=1,
            order=1,
            is_hidden=False,
        )
        self.hidden = QuestionTestCase.objects.create(
            question=self.question,
            source_uuid="66666666-6666-6666-6666-666666666666",
            description="secret case",
            property_name="solve",
            input_data={"value": 424242},
            expected_output=424242,
            order=2,
            is_hidden=True,
        )

    def test_sample_test_cases_are_only_public_ones(self):
        self.assertEqual(sample_test_cases(self.question), [self.public])

    def test_all_hidden_question_exposes_no_samples(self):
        self.public.is_hidden = True
        self.public.save()
        self.assertEqual(sample_test_cases(self.question), [])

    def test_question_detail_does_not_include_hidden_cases(self):
        response = self.client.get(f"/api/questions/{self.question.id}/")

        self.assertEqual(
            [tc["id"] for tc in response.data["sample_test_cases"]], [self.public.id]
        )
        self.assertNotIn("424242", str(response.data))

    @patch(
        "questions.views.run_test_cases",
        side_effect=lambda language, source_code, test_cases: _fake_run_test_cases(test_cases),
    )
    def test_submission_result_hides_hidden_case_details(self, mock_run):
        response = self.client.post(
            f"/api/questions/{self.question.id}/submissions/",
            {"language": "python", "source_code": "def solve(value):\n    return value"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)

        detail = self.client.get(f"/api/submissions/{response.data['id']}/")
        by_id = {r["test_case"]["id"]: r["test_case"] for r in detail.data["test_results"]}

        self.assertEqual(
            by_id[self.hidden.id],
            {"id": self.hidden.id, "description": "secret case", "is_hidden": True},
        )
        self.assertEqual(by_id[self.public.id]["input_data"], {"value": 1})
        self.assertFalse(by_id[self.public.id]["is_hidden"])


class ExpectedErrorGradingTests(TestCase):
    def setUp(self):
        question = Question.objects.create(
            title="Error Grading",
            description="",
            difficulty="EASY",
            source_slug="error-grading",
            source_name="Test",
            source_url="https://example.com/error-grading",
        )
        self.test_case = QuestionTestCase.objects.create(
            question=question,
            source_uuid="77777777-7777-7777-7777-777777777777",
            property_name="find",
            input_data={"array": [], "value": 3},
            expected_output={"error": "value not in array"},
            order=1,
            is_hidden=True,
        )

    def grade(self, stdout):
        with patch(
            "questions.execution.judge0.run_batch",
            return_value=[_judge0_result(stdout=stdout)],
        ):
            return run_test_cases("python", "", [self.test_case])[0]

    def test_raising_the_expected_error_passes(self):
        result = self.grade(
            '{"ok": false, "error": "ValueError: value not in array", "message": "value not in array"}'
        )
        self.assertTrue(result["passed"])

    def test_raising_a_different_error_fails(self):
        result = self.grade(
            '{"ok": false, "error": "NameError: name \'x\' is not defined", "message": "name \'x\' is not defined"}'
        )
        self.assertFalse(result["passed"])
        self.assertIn("different error", result["error_message"])
        self.assertNotIn("value not in array", result["error_message"])

    def test_returning_a_value_fails(self):
        result = self.grade('{"ok": true, "value": -1}')
        self.assertFalse(result["passed"])

    def test_unexpected_exception_fails_normal_case(self):
        self.test_case.expected_output = 1
        self.test_case.save()
        result = self.grade('{"ok": false, "error": "ValueError: boom", "message": "boom"}')
        self.assertFalse(result["passed"])

    def test_harness_reports_the_raw_exception_message(self):
        harness = build_harness("def find(array, value):\n    pass", "find")
        self.assertIn('"message": str(_e)', harness)


class Judge0ClientTests(TestCase):
    """judge0.run_batch turns every failure mode into Judge0Error."""

    def _response(self, json_data=None, status=200, json_error=None):
        response = MagicMock()
        response.status_code = status
        response.raise_for_status.side_effect = (
            requests.HTTPError(f"{status} error") if status >= 400 else None
        )
        if json_error:
            response.json.side_effect = json_error
        else:
            response.json.return_value = json_data
        return response

    def test_network_failure(self):
        with patch("questions.judge0.requests.post", side_effect=requests.ConnectionError("down")):
            with self.assertRaises(judge0.Judge0Error):
                judge0.run_batch("python", "print(1)", ["{}"])

    def test_timeout(self):
        with patch("questions.judge0.requests.post", side_effect=requests.Timeout("slow")):
            with self.assertRaises(judge0.Judge0Error):
                judge0.run_batch("python", "print(1)", ["{}"])

    def test_http_error_status(self):
        with patch("questions.judge0.requests.post", return_value=self._response(status=500)):
            with self.assertRaises(judge0.Judge0Error):
                judge0.run_batch("python", "print(1)", ["{}"])

    def test_non_json_response(self):
        bad = self._response(json_error=ValueError("not json"))
        with patch("questions.judge0.requests.post", return_value=bad):
            with self.assertRaises(judge0.Judge0Error):
                judge0.run_batch("python", "print(1)", ["{}"])

    def test_unexpected_json_shape(self):
        with patch("questions.judge0.requests.post", return_value=self._response([{"nope": 1}])):
            with self.assertRaises(judge0.Judge0Error):
                judge0.run_batch("python", "print(1)", ["{}"])

    def test_still_queued_after_polling(self):
        queued = self._response({"submissions": [{"status": {"id": 1}}]})
        with patch("questions.judge0.requests.post", return_value=self._response([{"token": "t"}])), \
                patch("questions.judge0.requests.get", return_value=queued), \
                patch("questions.judge0.time.sleep"):
            with self.assertRaises(judge0.Judge0Error):
                judge0.run_batch("python", "print(1)", ["{}"])

    def test_successful_batch_returns_results(self):
        done = self._response({"submissions": [{"status": {"id": 3, "description": "Accepted"}}]})
        with patch("questions.judge0.requests.post", return_value=self._response([{"token": "t"}])), \
                patch("questions.judge0.requests.get", return_value=done):
            results = judge0.run_batch("python", "print(1)", ["{}"])
        self.assertEqual(results[0]["status"]["id"], 3)

    def test_unsupported_language_is_not_a_runner_error(self):
        with self.assertRaises(ValueError) as raised:
            judge0.run_batch("cobol", "", [])
        self.assertNotIsInstance(raised.exception, judge0.Judge0Error)


class Judge0OutageApiTests(TestCase):
    """When Judge0 fails, the API answers 503 and nothing is left half-done."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="outage_user", email="outage@test.com", password="testpassword123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.question = Question.objects.create(
            title="Outage Question",
            description="",
            difficulty="EASY",
            source_slug="outage",
            source_name="Test",
            source_url="https://example.com/outage",
        )
        QuestionTestCase.objects.create(
            question=self.question,
            source_uuid="88888888-8888-8888-8888-888888888888",
            property_name="solve",
            input_data={"value": 1},
            expected_output=1,
            order=1,
            is_hidden=False,
        )
        self.body = {"language": "python", "source_code": "def solve(value):\n    return value"}

    @patch("questions.views.run_test_cases", side_effect=judge0.Judge0Error("down"))
    def test_submit_returns_503_and_records_error(self, mock_run):
        response = self.client.post(
            f"/api/questions/{self.question.id}/submissions/", self.body, format="json"
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("code runner", response.data["detail"])

        submission = Submission.objects.get()
        self.assertEqual(submission.status, Submission.Status.ERROR)
        self.assertEqual(submission.xp_earned, 0)
        self.assertFalse(SubmissionTestResult.objects.exists())
        self.assertFalse(
            UserQuestionProgress.objects.filter(user=self.user, question=self.question).exists()
        )

    @patch("questions.views.run_test_cases", side_effect=judge0.Judge0Error("down"))
    def test_run_returns_503(self, mock_run):
        response = self.client.post(
            f"/api/questions/{self.question.id}/run/", self.body, format="json"
        )
        self.assertEqual(response.status_code, 503)

    @patch("questions.views.run_test_cases", side_effect=judge0.Judge0Error("down"))
    def test_rest_of_the_app_keeps_working_during_outage(self, mock_run):
        self.client.post(
            f"/api/questions/{self.question.id}/submissions/", self.body, format="json"
        )

        for url in ("/api/questions/", f"/api/questions/{self.question.id}/", "/api/progress/me/"):
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 200)


class PublicSampleMigrationTests(TestCase):
    """Migration 0012: questions whose cases were all hidden get a public first case."""

    def test_first_case_becomes_public_only_when_none_are(self):
        from importlib import import_module

        from django.apps import apps as django_apps

        migration = import_module("questions.migrations.0012_public_sample_test_case")

        def make_question(slug, visible_second):
            question = Question.objects.create(
                title=slug, description="", difficulty="EASY",
                source_slug=slug, source_name="Test", source_url=f"https://example.com/{slug}",
            )
            for order in (1, 2):
                QuestionTestCase.objects.create(
                    question=question,
                    source_uuid=f"9999999{order}-0000-0000-0000-{abs(hash(slug)) % 10**12:012d}",
                    property_name="solve",
                    input_data={},
                    expected_output=0,
                    order=order,
                    is_hidden=not (visible_second and order == 2),
                )
            return question

        all_hidden = make_question("all-hidden", visible_second=False)
        has_public = make_question("has-public", visible_second=True)

        migration.publish_first_test_case(django_apps, None)

        self.assertEqual(
            list(all_hidden.test_cases.filter(is_hidden=False).values_list("order", flat=True)),
            [1],
        )
        self.assertEqual(
            list(has_public.test_cases.filter(is_hidden=False).values_list("order", flat=True)),
            [2],
        )


def _github_response(items=None, status=200, json_error=None):
    response = MagicMock()
    response.raise_for_status.side_effect = (
        requests.HTTPError(f"{status} error") if status >= 400 else None
    )
    if json_error:
        response.json.side_effect = json_error
    else:
        response.json.return_value = {"items": items or []}
    return response


GITHUB_REPO = {
    "full_name": "TheAlgorithms/Python",
    "html_url": "https://github.com/TheAlgorithms/Python",
    "description": "All algorithms implemented in Python",
    "stargazers_count": 190000,
    "language": "Python",
}


class GitHubResourcesServiceTests(TestCase):
    """questions.resources: stored in the DB, sanitised, and never raises."""

    def test_returns_parsed_repositories(self):
        with patch("questions.resources.requests.get", return_value=_github_response([GITHUB_REPO])) as get:
            result = topic_resources("Searching")

        self.assertEqual(result["topic"], "Searching")
        self.assertTrue(result["available"])
        self.assertEqual(
            result["resources"],
            [{
                "name": "TheAlgorithms/Python",
                "url": "https://github.com/TheAlgorithms/Python",
                "description": "All algorithms implemented in Python",
                "stars": 190000,
                "language": "Python",
            }],
        )
        self.assertEqual(
            get.call_args.kwargs["params"]["q"], "topic:algorithms topic:searching-algorithms"
        )
        self.assertEqual(get.call_args.kwargs["timeout"], 5)

    def test_topics_map_to_github_topic_tags(self):
        with patch("questions.resources.requests.get", return_value=_github_response()) as get:
            topic_resources("Bit Manipulation & Math")
            self.assertEqual(
                get.call_args.kwargs["params"]["q"], "topic:algorithms topic:bit-manipulation"
            )
            topic_resources("Heaps & Tries")  # not in TOPIC_TAGS -> slug
            self.assertEqual(
                get.call_args.kwargs["params"]["q"], "topic:algorithms topic:heaps-tries"
            )

    def test_every_seeded_topic_has_a_tag(self):
        from questions.resources import TOPIC_TAGS

        self.assertEqual(
            set(Topic.objects.values_list("name", flat=True)) - set(TOPIC_TAGS), set()
        )

    def test_results_are_stored_in_the_database_per_topic(self):
        with patch("questions.resources.requests.get", return_value=_github_response([GITHUB_REPO])) as get:
            topic_resources("Graphs")
            topic_resources("Graphs")
            topic_resources("Trees")
        self.assertEqual(get.call_count, 2)

        row = TopicResourceCache.objects.get(query="topic:algorithms topic:graph-algorithms")
        self.assertEqual(row.resources[0]["name"], "TheAlgorithms/Python")
        self.assertIsNotNone(row.fetched_at)

    def test_results_are_refreshed_after_a_day(self):
        with patch("questions.resources.requests.get", return_value=_github_response([GITHUB_REPO])):
            topic_resources("Graphs")
        TopicResourceCache.objects.update(fetched_at=timezone.now() - timedelta(hours=25))

        newer = {**GITHUB_REPO, "full_name": "someone/newer"}
        with patch("questions.resources.requests.get", return_value=_github_response([newer])) as get:
            result = topic_resources("Graphs")

        self.assertEqual(get.call_count, 1)
        self.assertEqual(result["resources"][0]["name"], "someone/newer")
        self.assertFalse(result["stale"])

    def test_outage_serves_last_saved_results(self):
        with patch("questions.resources.requests.get", return_value=_github_response([GITHUB_REPO])):
            topic_resources("Graphs")
        TopicResourceCache.objects.update(fetched_at=timezone.now() - timedelta(days=3))

        with patch("questions.resources.requests.get", side_effect=requests.ConnectionError("down")):
            result = topic_resources("Graphs")

        self.assertTrue(result["available"])
        self.assertTrue(result["stale"])
        self.assertEqual(result["resources"][0]["name"], "TheAlgorithms/Python")

    def test_retries_after_failure_window(self):
        with patch("questions.resources.requests.get", side_effect=requests.ConnectionError("down")):
            topic_resources("Graphs")
        TopicResourceCache.objects.update(failed_at=timezone.now() - timedelta(minutes=6))

        with patch("questions.resources.requests.get", return_value=_github_response([GITHUB_REPO])) as get:
            result = topic_resources("Graphs")

        self.assertEqual(get.call_count, 1)
        self.assertTrue(result["available"])
        self.assertIsNone(TopicResourceCache.objects.get().failed_at)

    def test_non_github_links_are_dropped(self):
        evil = {**GITHUB_REPO, "html_url": "javascript:alert(1)"}
        with patch("questions.resources.requests.get", return_value=_github_response([evil, GITHUB_REPO])):
            result = topic_resources("Strings")
        self.assertEqual([r["url"] for r in result["resources"]], [GITHUB_REPO["html_url"]])

    def test_missing_fields_and_long_descriptions_are_handled(self):
        sparse = {"full_name": "a/b", "html_url": "https://github.com/a/b", "description": "x" * 500}
        with patch("questions.resources.requests.get", return_value=_github_response([sparse])):
            repo = topic_resources("Sorting")["resources"][0]
        self.assertEqual(len(repo["description"]), 200)
        self.assertEqual(repo["stars"], 0)
        self.assertEqual(repo["language"], "")

    def test_every_failure_mode_without_saved_results_is_unavailable(self):
        failures = {
            "network": dict(side_effect=requests.ConnectionError("down")),
            "timeout": dict(side_effect=requests.Timeout("slow")),
            "rate limited": dict(return_value=_github_response(status=403)),
            "server error": dict(return_value=_github_response(status=500)),
            "not json": dict(return_value=_github_response(json_error=ValueError("bad"))),
            "wrong shape": dict(return_value=MagicMock(
                raise_for_status=MagicMock(), json=MagicMock(return_value={"oops": 1})
            )),
        }
        for label, behaviour in failures.items():
            with self.subTest(label):
                TopicResourceCache.objects.all().delete()
                with patch("questions.resources.requests.get", **behaviour):
                    result = topic_resources("Arrays")
                self.assertEqual(
                    result,
                    {"topic": "Arrays", "available": False, "stale": False, "resources": []},
                )

    def test_failures_are_cached_briefly_so_github_is_not_hammered(self):
        with patch("questions.resources.requests.get", side_effect=requests.ConnectionError("down")) as get:
            topic_resources("Recursion")
            topic_resources("Recursion")
        self.assertEqual(get.call_count, 1)

    def test_optional_token_is_sent_when_configured(self):
        with patch("questions.resources.GITHUB_TOKEN", "abc123"), \
                patch("questions.resources.requests.get", return_value=_github_response()) as get:
            topic_resources("Hash Tables")
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer abc123")


class QuestionResourcesApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="resources_user", email="resources@test.com", password="testpassword123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.question = Question.objects.create(
            title="Resources Question",
            description="",
            difficulty="EASY",
            source_slug="resources",
            source_name="Test",
            source_url="https://example.com/resources",
        )
        topic, _ = Topic.objects.get_or_create(name="Searching")
        QuestionTopic.objects.create(question=self.question, topic=topic)
        self.url = f"/api/questions/{self.question.id}/resources/"

    def test_returns_resources_for_question_topic(self):
        with patch("questions.resources.requests.get", return_value=_github_response([GITHUB_REPO])):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["topic"], "Searching")
        self.assertEqual(response.data["resources"][0]["name"], "TheAlgorithms/Python")

    def test_question_without_topic_uses_title(self):
        self.question.question_topics.all().delete()
        with patch("questions.resources.requests.get", return_value=_github_response()):
            response = self.client.get(self.url)
        self.assertEqual(response.data["topic"], "Resources Question")

    def test_github_outage_is_still_200_and_core_features_work(self):
        with patch("questions.resources.requests.get", side_effect=requests.ConnectionError("down")):
            response = self.client.get(self.url)

            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.data["available"])

            for url in ("/api/questions/", f"/api/questions/{self.question.id}/", "/api/progress/me/"):
                with self.subTest(url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_requires_login(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_unknown_question_is_404(self):
        self.assertEqual(self.client.get("/api/questions/999999/resources/").status_code, 404)

    def test_unpublished_question_is_404(self):
        self.question.is_published = False
        self.question.save()
        with patch("questions.resources.requests.get") as get:
            self.assertEqual(self.client.get(self.url).status_code, 404)
        get.assert_not_called()
