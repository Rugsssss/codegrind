from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from rest_framework.test import APIClient

from moderation.permissions import MODERATOR_GROUP
from questions.models import Question, TestCase as QuestionTestCase, Topic


User = get_user_model()


class ModeratorApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="student_one", email="student@example.com", password="test-password-123"
        )
        self.moderator = User.objects.create_user(
            username="content_mod", email="moderator@example.com", password="test-password-123"
        )
        group, _ = Group.objects.get_or_create(name=MODERATOR_GROUP)
        self.moderator.groups.add(group)
        self.arrays = Topic.objects.get(name="Arrays")

    def sign_in(self, user):
        self.client.force_authenticate(user=user)

    def draft_payload(self):
        return {
            "title": "Two Sum Manual",
            "description": "Return indices of two numbers adding to target.",
            "difficulty": "EASY",
            "topic_ids": [self.arrays.id],
        }

    def create_draft(self):
        self.sign_in(self.moderator)
        response = self.client.post("/api/moderation/questions/", self.draft_payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def create_case(self, question_id, hidden=False, expected=None):
        return self.client.post(
            f"/api/moderation/questions/{question_id}/tests/",
            {
                "description": "Two sum test",
                "property_name": "two_sum",
                "input_data": {"numbers": [2, 7], "target": 9},
                "expected_output": [0, 1] if expected is None else expected,
                "is_hidden": hidden,
                "order": 2 if hidden else 1,
            },
            format="json",
        )

    def test_student_cannot_manage_questions(self):
        self.sign_in(self.user)
        self.assertEqual(self.client.get("/api/moderation/questions/").status_code, 403)
        self.assertEqual(self.client.post("/api/moderation/questions/", self.draft_payload(), format="json").status_code, 403)

    def test_anonymous_cannot_manage_questions(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get("/api/moderation/questions/").status_code, (401, 403))

    def test_moderator_status_is_available_to_authenticated_students(self):
        self.sign_in(self.user)
        self.assertEqual(self.client.get("/api/moderation/me/").data["is_moderator"], False)
        self.sign_in(self.moderator)
        self.assertEqual(self.client.get("/api/moderation/me/").data["is_moderator"], True)

    def test_creating_question_starts_as_draft(self):
        pk = self.create_draft()
        question = Question.objects.get(pk=pk)
        self.assertEqual(question.source_name, "CodeGrind")
        self.assertEqual(question.question_topics.count(), 1)
        self.assertFalse(question.is_published)
        self.assertTrue(question.source_slug.startswith("cg-"))
        self.assertEqual(question.source_url, "")

    def test_invalid_topic_rejected(self):
        self.sign_in(self.moderator)
        payload = self.draft_payload()
        payload["topic_ids"] = [999999]
        result = self.client.post("/api/moderation/questions/", payload, format="json")
        self.assertEqual(result.status_code, 400)
        self.assertEqual(Question.objects.filter(title=payload["title"]).count(), 0)

    def test_draft_not_visible_to_students(self):
        pk = self.create_draft()
        self.sign_in(self.user)
        listing = self.client.get("/api/questions/")
        self.assertEqual(listing.status_code, 200)
        self.assertNotIn(pk, [q["id"] for q in listing.data])
        self.assertEqual(self.client.get(f"/api/questions/{pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/api/questions/{pk}/run/", {}, format="json").status_code, 404)
        self.assertEqual(self.client.post(f"/api/questions/{pk}/submissions/", {}, format="json").status_code, 400)

    def test_publish_requires_public_and_hidden_test(self):
        pk = self.create_draft()
        url = f"/api/moderation/questions/{pk}/publish/"
        self.assertEqual(self.client.post(url).status_code, 400)
        self.assertEqual(self.create_case(pk, hidden=False).status_code, 201)
        self.assertEqual(self.client.post(url).status_code, 400)
        self.assertEqual(self.create_case(pk, hidden=True).status_code, 201)
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertTrue(Question.objects.get(pk=pk).is_published)
        self.sign_in(self.user)
        self.assertEqual(self.client.get(f"/api/questions/{pk}/").status_code, 200)

    def test_students_cannot_publish(self):
        pk = self.create_draft()
        self.sign_in(self.user)
        self.assertEqual(self.client.post(f"/api/moderation/questions/{pk}/publish/").status_code, 403)

    def test_published_question_is_read_only_until_unpublished(self):
        pk = self.create_draft()
        self.create_case(pk, hidden=False)
        self.create_case(pk, hidden=True)
        self.client.post(f"/api/moderation/questions/{pk}/publish/")
        edit = self.client.patch(
            f"/api/moderation/questions/{pk}/",
            {"description": "Changed"}, format="json",
        )
        self.assertEqual(edit.status_code, 400)
        self.assertEqual(self.create_case(pk, hidden=True).status_code, 400)
        self.assertEqual(self.client.post(f"/api/moderation/questions/{pk}/unpublish/").status_code, 200)
        edit = self.client.patch(
            f"/api/moderation/questions/{pk}/",
            {"description": "Now edited"}, format="json",
        )
        self.assertEqual(edit.status_code, 200)
        self.assertEqual(Question.objects.get(pk=pk).description, "Now edited")

    def test_tests_are_editable_and_deletable_for_drafts(self):
        pk = self.create_draft()
        created = self.create_case(pk)
        self.assertEqual(created.status_code, 201)
        test_id = created.data["id"]
        self.assertEqual(QuestionTestCase.objects.get(pk=test_id).property_name, "two_sum")
        changed = self.client.patch(
            f"/api/moderation/tests/{test_id}/", {"description": "Edited test"}, format="json",
        )
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(self.client.delete(f"/api/moderation/tests/{test_id}/").status_code, 204)
        self.assertFalse(QuestionTestCase.objects.filter(pk=test_id).exists())

    def test_invalid_function_and_input_field_names_rejected(self):
        pk = self.create_draft()
        invalid = self.client.post(
            f"/api/moderation/questions/{pk}/tests/",
            {"property_name": "some function", "input_data": {"not valid": 1}, "expected_output": 1},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)

    def test_published_questions_in_recommendations_only(self):
        pk = self.create_draft()
        self.sign_in(self.user)
        self.user.target_company = "Google"
        self.user.save(update_fields=["target_company"])
        result = self.client.get("/api/questions/recommendations/")
        self.assertEqual(result.status_code, 200)
        self.assertNotIn(pk, [question["id"] for question in result.data])

    def test_moderator_dashboard_counts_drafts(self):
        self.create_draft()
        resp = self.client.get("/api/moderation/summary/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data["draft_questions"], 1)
