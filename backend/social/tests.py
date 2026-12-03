from django.contrib.auth import get_user_model
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from progress.models import UserProgress, UserQuestionProgress

from .models import FriendRequest, GroupGoal, GroupMembership, Notification, StudyGroup
from .services import accept_group_invite, create_group, invite_to_group

from questions.models import (Question, Submission,)


User = get_user_model()

# The daily challenge is picked from the date, so on some days it would be one
# of the questions these tests submit, doubling XP. Keep XP deterministic;
# DailyChallengeTests turn it back on explicitly.
from unittest.mock import patch as _patch  # noqa: E402

_patch("progress.services.daily_question", return_value=None).start()


class SocialApiTests(TestCase):

    def setUp(self):
        self.kyle = User.objects.create_user(
            username="kyle",
            email="kyle@test.com",
            password="testpassword123",
        )

        self.alan = User.objects.create_user(
            username="alan",
            email="alan@test.com",
            password="testpassword123",
        )

        self.stranger = User.objects.create_user(
            username="stranger",
            email="stranger@test.com",
            password="testpassword123",
        )

        UserProgress.objects.create(
            user=self.kyle,
            total_xp=500,
            current_streak=5,
        )

        UserProgress.objects.create(
            user=self.alan,
            total_xp=700,
            current_streak=3,
        )

        UserProgress.objects.create(
            user=self.stranger,
            total_xp=1000,
            current_streak=10,
        )

        self.client = APIClient()

    def test_user_can_send_friend_request(self):
        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.post(
            "/api/social/friend-requests/",
            {
                "username": "alan",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            201,
        )

        self.assertEqual(
            FriendRequest.objects.count(),
            1,
        )

        friend_request = FriendRequest.objects.get()

        self.assertEqual(
            friend_request.sender,
            self.kyle,
        )

        self.assertEqual(
            friend_request.receiver,
            self.alan,
        )

        self.assertEqual(
            friend_request.status,
            FriendRequest.Status.PENDING,
        )

    def test_user_cannot_friend_themselves(self):
        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.post(
            "/api/social/friend-requests/",
            {
                "username": "kyle",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertEqual(
            FriendRequest.objects.count(),
            0,
        )

    def test_reverse_duplicate_request_is_rejected(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
        )

        self.client.force_authenticate(
            user=self.alan
        )

        response = self.client.post(
            "/api/social/friend-requests/",
            {
                "username": "kyle",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            400,
        )

        self.assertEqual(
            FriendRequest.objects.count(),
            1,
        )

    def test_receiver_can_accept_request(self):
        friend_request = FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
        )

        self.client.force_authenticate(
            user=self.alan
        )

        response = self.client.post(
            (
                "/api/social/friend-requests/"
                f"{friend_request.id}/accept/"
            )
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        friend_request.refresh_from_db()

        self.assertEqual(
            friend_request.status,
            FriendRequest.Status.ACCEPTED,
        )

    def test_sender_cannot_accept_own_request(self):
        friend_request = FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.post(
            (
                "/api/social/friend-requests/"
                f"{friend_request.id}/accept/"
            )
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_accepted_friend_appears_in_friend_list(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
            status=FriendRequest.Status.ACCEPTED,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/friends/"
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
            response.data[0]["username"],
            "alan",
        )

        self.assertEqual(
            response.data[0]["total_xp"],
            700,
        )

    def test_global_leaderboard_orders_by_xp(self):
        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/leaderboard/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        usernames = [
            entry["username"]
            for entry in response.data
        ]

        self.assertEqual(
            usernames,
            [
                "stranger",
                "alan",
                "kyle",
            ],
        )

        self.assertEqual(
            response.data[0]["rank"],
            1,
        )

    def test_friends_leaderboard_excludes_strangers(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
            status=FriendRequest.Status.ACCEPTED,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/leaderboard/?scope=friends"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        usernames = [
            entry["username"]
            for entry in response.data
        ]

        self.assertEqual(
            usernames,
            [
                "alan",
                "kyle",
            ],
        )

        self.assertNotIn(
            "stranger",
            usernames,
        )

    def test_user_can_search_for_other_users(self):
        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/users/?search=ami"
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
            response.data[0]["username"],
            "alan",
        )

        self.assertEqual(
            response.data[0]["total_xp"],
            700,
        )

        self.assertEqual(
            response.data[0]["relationship_status"],
            "NONE",
        )

    def test_user_search_excludes_current_user(self):
        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/users/?search=kar"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        usernames = [
            user["username"]
            for user in response.data
        ]

        self.assertNotIn(
            "kyle",
            usernames,
        )

    def test_user_search_requires_two_characters(self):
        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/users/?search=a"
        )

        self.assertEqual(
            response.status_code,
            400,
        )

    def test_search_shows_outgoing_pending_request(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/users/?search=alan"
        )

        self.assertEqual(
            response.data[0]["relationship_status"],
            "PENDING_OUTGOING",
        )

    def test_search_shows_incoming_pending_request(self):
        FriendRequest.objects.create(
            sender=self.alan,
            receiver=self.kyle,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/users/?search=alan"
        )

        self.assertEqual(
            response.data[0]["relationship_status"],
            "PENDING_INCOMING",
        )

    def test_search_shows_existing_friendship(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
            status=FriendRequest.Status.ACCEPTED,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/users/?search=alan"
        )

        self.assertEqual(
            response.data[0]["relationship_status"],
            "FRIENDS",
        )

    def test_friends_activity_only_shows_friend_solved_activity(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
            status=FriendRequest.Status.ACCEPTED,
        )

        question = Question.objects.create(
            title="Friend Activity Question",
            description="Test activity.",
            difficulty=Question.Difficulty.MEDIUM,
            source_slug="friend-activity",
            source_name="Test",
            source_url="https://example.com/friend-activity",
        )

        Submission.objects.create(
            user=self.alan,
            question=question,
            language="python",
            source_code="SECRET FRIEND CODE",
            status=Submission.Status.PASSED,
            passed_tests=10,
            total_tests=10,
            xp_earned=100,
        )

        Submission.objects.create(
            user=self.stranger,
            question=question,
            language="python",
            source_code="SECRET STRANGER CODE",
            status=Submission.Status.PASSED,
            passed_tests=10,
            total_tests=10,
            xp_earned=100,
        )

        self.client.force_authenticate(
            user=self.kyle
        )

        response = self.client.get(
            "/api/social/activity/"
        )

        self.assertEqual(
            response.status_code,
            200,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

        activity = response.data[0]

        self.assertEqual(
            activity["username"],
            "alan",
        )

        self.assertEqual(
            activity["question_title"],
            "Friend Activity Question",
        )

        self.assertEqual(
            activity["xp_earned"],
            100,
        )

        self.assertNotIn(
            "source_code",
            activity,
        )

        self.assertNotIn(
            "test_results",
            activity,
        )


class GroupApiTests(TestCase):

    def setUp(self):
        self.users = [
            User.objects.create_user(
                username=f"user{i}",
                email=f"user{i}@test.com",
                password="testpassword123",
            )
            for i in range(6)
        ]
        self.owner = self.users[0]

        # owner is friends with everyone else
        for other in self.users[1:]:
            FriendRequest.objects.create(
                sender=self.owner,
                receiver=other,
                status=FriendRequest.Status.ACCEPTED,
            )

        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user=user)
        return self.client

    def test_create_group_and_invite_friend(self):
        response = self.as_user(self.owner).post(
            "/api/social/group/", {"name": "Grinders"}
        )
        self.assertEqual(response.status_code, 201)

        response = self.client.post(
            "/api/social/group/invites/", {"username": "user1"}
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            [(m["username"], m["status"]) for m in response.data["members"]],
            [("user0", "ACTIVE"), ("user1", "INVITED")],
        )

    def test_invitee_accepts_and_sees_group(self):
        self.as_user(self.owner).post("/api/social/group/", {})
        self.client.post("/api/social/group/invites/", {"username": "user1"})

        invites = self.as_user(self.users[1]).get("/api/social/group/").data["invites"]
        self.assertEqual(len(invites), 1)

        self.client.post(f"/api/social/group/invites/{invites[0]['id']}/accept/")

        group = self.client.get("/api/social/group/").data["group"]
        self.assertEqual(group["name"], "user0's room")
        self.assertEqual(len(group["members"]), 2)

    def test_group_is_capped_at_four_including_pending_invites(self):
        self.as_user(self.owner).post("/api/social/group/", {})

        for name in ("user1", "user2", "user3"):
            self.assertEqual(
                self.client.post(
                    "/api/social/group/invites/", {"username": name}
                ).status_code,
                201,
            )

        response = self.client.post(
            "/api/social/group/invites/", {"username": "user4"}
        )
        self.assertEqual(response.status_code, 400)

    def test_can_only_invite_friends(self):
        stranger = User.objects.create_user(
            username="stranger", email="s@test.com", password="x"
        )
        self.as_user(self.owner).post("/api/social/group/", {})

        response = self.client.post(
            "/api/social/group/invites/", {"username": stranger.username}
        )
        self.assertEqual(response.status_code, 400)

    def test_user_can_only_be_in_one_group(self):
        self.as_user(self.users[1]).post("/api/social/group/", {})
        self.as_user(self.owner).post("/api/social/group/", {})

        response = self.client.post(
            "/api/social/group/invites/", {"username": "user1"}
        )
        self.assertEqual(response.status_code, 400)

    def test_last_member_leaving_deletes_group(self):
        self.as_user(self.owner).post("/api/social/group/", {})
        self.client.post("/api/social/group/leave/")

        self.assertFalse(StudyGroup.objects.exists())

    def test_group_leaderboard_only_includes_active_members(self):
        self.as_user(self.owner).post("/api/social/group/", {})
        self.client.post("/api/social/group/invites/", {"username": "user1"})
        self.client.post("/api/social/group/invites/", {"username": "user2"})
        invite = GroupMembership.objects.get(user=self.users[1])
        self.as_user(self.users[1]).post(
            f"/api/social/group/invites/{invite.id}/accept/"
        )

        usernames = {
            row["username"]
            for row in self.as_user(self.owner).get(
                "/api/social/leaderboard/?scope=group"
            ).data
        }
        self.assertEqual(usernames, {"user0", "user1"})

    def test_remove_friend(self):
        response = self.as_user(self.owner).delete("/api/social/friends/" + str(self.users[1].id) + "/")
        self.assertEqual(response.status_code, 204)

        friends = self.client.get("/api/social/friends/").data
        self.assertNotIn("user1", [f["username"] for f in friends])



class NotificationApiTests(TestCase):
    """Notifications created by social actions, and the notification endpoints."""

    def setUp(self):
        self.kyle = User.objects.create_user(
            username="kyle", email="kyle@test.com", password="testpassword123"
        )
        self.alan = User.objects.create_user(
            username="alan", email="alan@test.com", password="testpassword123"
        )
        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user=user)

    def befriend(self):
        FriendRequest.objects.create(
            sender=self.kyle,
            receiver=self.alan,
            status=FriendRequest.Status.ACCEPTED,
        )

    def notify(self, recipient, title="Hi", is_read=False):
        return Notification.objects.create(
            recipient=recipient,
            notification_type=Notification.NotificationType.LEVEL_UP,
            title=title,
            message="message",
            is_read=is_read,
        )

    def types_for(self, user):
        # Badge unlocks (e.g. Squad Up) are covered by the gamification tests.
        return list(
            Notification.objects.filter(recipient=user)
            .exclude(notification_type="BADGE_EARNED")
            .values_list("notification_type", flat=True)
        )

    def test_friend_request_notifies_receiver_only(self):
        self.as_user(self.kyle)
        self.client.post(
            "/api/social/friend-requests/", {"username": "alan"}, format="json"
        )

        self.assertEqual(self.types_for(self.alan), ["FRIEND_REQUEST"])
        self.assertEqual(self.types_for(self.kyle), [])

    def test_accepting_request_notifies_sender(self):
        request = FriendRequest.objects.create(sender=self.kyle, receiver=self.alan)

        self.as_user(self.alan)
        self.client.post(f"/api/social/friend-requests/{request.id}/accept/")

        self.assertEqual(self.types_for(self.kyle), ["FRIEND_ACCEPTED"])

    def test_rejecting_request_notifies_sender(self):
        request = FriendRequest.objects.create(sender=self.kyle, receiver=self.alan)

        self.as_user(self.alan)
        self.client.post(f"/api/social/friend-requests/{request.id}/reject/")

        self.assertEqual(self.types_for(self.kyle), ["FRIEND_REJECTED"])

    def test_group_invite_and_accept_notify_both_sides(self):
        self.befriend()
        self.as_user(self.kyle)
        self.client.post("/api/social/group/", {"name": "grinders"}, format="json")
        self.client.post(
            "/api/social/group/invites/", {"username": "alan"}, format="json"
        )
        self.assertEqual(self.types_for(self.alan), ["GROUP_INVITE"])

        invite = GroupMembership.objects.get(user=self.alan)
        self.as_user(self.alan)
        self.client.post(f"/api/social/group/invites/{invite.id}/accept/")

        self.assertEqual(self.types_for(self.kyle), ["GROUP_INVITE_ACCEPTED"])

    def test_declining_group_invite_notifies_inviter(self):
        self.befriend()
        self.as_user(self.kyle)
        self.client.post("/api/social/group/", {}, format="json")
        self.client.post(
            "/api/social/group/invites/", {"username": "alan"}, format="json"
        )

        invite = GroupMembership.objects.get(user=self.alan)
        self.as_user(self.alan)
        self.client.post(f"/api/social/group/invites/{invite.id}/decline/")

        self.assertEqual(self.types_for(self.kyle), ["GROUP_INVITE_REJECTED"])

    def test_list_returns_only_own_notifications_newest_first(self):
        self.notify(self.kyle, title="older")
        self.notify(self.kyle, title="newer")
        self.notify(self.alan, title="not yours")

        self.as_user(self.kyle)
        response = self.client.get("/api/social/notifications/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [n["title"] for n in response.data], ["newer", "older"]
        )
        self.assertEqual(
            set(response.data[0]),
            {"id", "title", "message", "notification_type", "is_read", "created_at"},
        )

    def test_mark_one_as_read(self):
        notification = self.notify(self.kyle)

        self.as_user(self.kyle)
        response = self.client.post(
            f"/api/social/notifications/{notification.id}/read/"
        )

        self.assertEqual(response.status_code, 200)
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)

    def test_cannot_mark_someone_elses_notification(self):
        notification = self.notify(self.alan)

        self.as_user(self.kyle)
        response = self.client.post(
            f"/api/social/notifications/{notification.id}/read/"
        )

        self.assertEqual(response.status_code, 404)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)

    def test_read_all_only_touches_own_notifications(self):
        self.notify(self.kyle)
        self.notify(self.kyle)
        theirs = self.notify(self.alan)

        self.as_user(self.kyle)
        response = self.client.post("/api/social/notifications/read-all/")

        self.assertEqual(response.status_code, 204)
        self.assertFalse(
            Notification.objects.filter(recipient=self.kyle, is_read=False).exists()
        )
        theirs.refresh_from_db()
        self.assertFalse(theirs.is_read)

    def test_notification_endpoints_require_login(self):
        notification = self.notify(self.kyle)

        for method, url in (
            ("get", "/api/social/notifications/"),
            ("post", f"/api/social/notifications/{notification.id}/read/"),
            ("post", "/api/social/notifications/read-all/"),
        ):
            with self.subTest(url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 403)


class GroupGoalTests(TestCase):
    """Shared prep-room goals (FR12): creation rules, room-scoped progress,
    completion on a member's solve, and access control."""

    def setUp(self):
        self.client = APIClient()
        make = lambda name: User.objects.create_user(  # noqa: E731
            username=name, email=f"{name}@test.com", password="testpassword123"
        )
        self.kyle, self.alan, self.outsider = make("kyle"), make("alan"), make("outsider")
        for user in (self.kyle, self.alan, self.outsider):
            UserProgress.objects.create(user=user)

        FriendRequest.objects.create(
            sender=self.kyle, receiver=self.alan, status=FriendRequest.Status.ACCEPTED
        )
        self.group = create_group(self.kyle, "Grinders")
        accept_group_invite(invite_to_group(self.kyle, self.alan), self.alan)

        self.questions = [
            Question.objects.create(
                title=f"Goal Q{i}",
                description="",
                difficulty=difficulty,
                source_slug=f"goal-q{i}",
                source_name="Test",
                source_url=f"https://example.com/goal-q{i}",
            )
            for i, difficulty in enumerate(["EASY", "EASY", "MEDIUM", "MEDIUM", "HARD"])
        ]
        Notification.objects.all().delete()

    def as_user(self, user):
        self.client.force_authenticate(user=user)

    def create(self, user=None, **data):
        self.as_user(user or self.kyle)
        return self.client.post(
            "/api/social/group/goals/", {"target_count": 2, **data}, format="json"
        )

    def solve(self, user, question, when=None):
        return UserQuestionProgress.objects.create(
            user=user, question=question, first_solved_at=when or timezone.now()
        )

    def goals(self, user=None):
        self.as_user(user or self.kyle)
        return self.client.get("/api/social/group/goals/").data

    # --- creation -----------------------------------------------------------

    def test_member_creates_goal_and_others_are_notified(self):
        response = self.create(title="Medium week", target_count=3, difficulty="MEDIUM")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["title"], "Medium week")
        self.assertEqual(response.data["status"], "ACTIVE")
        self.assertEqual(response.data["progress"], 0)
        self.assertEqual(
            list(
                Notification.objects.exclude(notification_type="BADGE_EARNED")
                .values_list("recipient__username", "notification_type")
            ),
            [("alan", "GROUP_GOAL_CREATED")],
        )

    def test_default_title_describes_the_goal(self):
        response = self.create(target_count=4, difficulty="HARD")
        self.assertEqual(response.data["title"], "Solve 4 hard questions")

    def test_invalid_goals_are_rejected(self):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        cases = {
            "zero target": {"target_count": 0},
            "target too big": {"target_count": GroupGoal.MAX_TARGET + 1},
            "not a number": {"target_count": "lots"},
            "bad difficulty": {"difficulty": "IMPOSSIBLE"},
            "past deadline": {"deadline": yesterday},
            "bad date": {"deadline": "next friday"},
        }
        for label, data in cases.items():
            with self.subTest(label):
                self.assertEqual(self.create(**data).status_code, 400)
        self.assertFalse(GroupGoal.objects.exists())

    def test_users_without_a_group_cannot_create_goals(self):
        response = self.create(user=self.outsider)
        self.assertEqual(response.status_code, 400)

    def test_active_goal_limit(self):
        for _ in range(GroupGoal.MAX_ACTIVE_PER_GROUP):
            self.assertEqual(self.create().status_code, 201)
        self.assertEqual(self.create().status_code, 400)

    # --- room-scoped progress ----------------------------------------------

    def test_progress_counts_member_solves_after_goal_was_set(self):
        self.solve(self.kyle, self.questions[0], when=timezone.now() - timedelta(days=1))
        goal_id = self.create(target_count=5).data["id"]

        self.solve(self.kyle, self.questions[1])
        self.solve(self.alan, self.questions[2])
        self.solve(self.outsider, self.questions[3])  # not in the group

        goal = next(g for g in self.goals() if g["id"] == goal_id)
        self.assertEqual(goal["progress"], 2)
        self.assertEqual(
            {m["username"]: m["solved"] for m in goal["members"]},
            {"kyle": 1, "alan": 1},
        )

    def test_progress_respects_difficulty_and_deadline(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        goal_id = self.create(target_count=5, difficulty="MEDIUM", deadline=tomorrow.isoformat()).data["id"]

        self.solve(self.kyle, self.questions[0])  # easy: doesn't count
        self.solve(self.kyle, self.questions[2])  # medium: counts
        self.solve(self.alan, self.questions[3], when=timezone.now() + timedelta(days=3))  # after deadline

        goal = next(g for g in self.goals() if g["id"] == goal_id)
        self.assertEqual(goal["progress"], 1)

    def test_goals_are_only_visible_to_the_group(self):
        self.create()
        self.assertEqual(len(self.goals(self.alan)), 1)
        self.assertEqual(self.goals(self.outsider), [])

    # --- completion ---------------------------------------------------------

    def _passed_submission(self, user, question):
        return Submission.objects.create(
            user=user,
            question=question,
            language="python",
            source_code="",
            status=Submission.Status.PASSED,
            passed_tests=1,
            total_tests=1,
        )

    def test_member_solve_completes_goal_and_notifies_everyone_once(self):
        from progress.services import record_submission_progress

        goal_id = self.create(title="Duo", target_count=2).data["id"]
        Notification.objects.all().delete()

        record_submission_progress(self._passed_submission(self.kyle, self.questions[0]))
        self.assertEqual(GroupGoal.objects.get(pk=goal_id).completed_at, None)

        record_submission_progress(self._passed_submission(self.alan, self.questions[1]))
        goal = GroupGoal.objects.get(pk=goal_id)
        self.assertIsNotNone(goal.completed_at)

        completed = Notification.objects.filter(notification_type="GROUP_GOAL_COMPLETED")
        self.assertEqual(
            sorted(completed.values_list("recipient__username", flat=True)), ["alan", "kyle"]
        )
        self.assertIn("alan landed the final solve", completed.first().message)

        # More solves don't re-complete or re-notify.
        record_submission_progress(self._passed_submission(self.kyle, self.questions[2]))
        self.assertEqual(completed.count(), 2)
        self.assertEqual(self.goals()[0]["status"], "COMPLETED")
        self.assertEqual(self.goals()[0]["progress"], 2)

    def test_partial_submission_does_not_count(self):
        from progress.services import record_submission_progress

        goal_id = self.create(target_count=1).data["id"]
        submission = self._passed_submission(self.kyle, self.questions[0])
        submission.status = Submission.Status.FAILED
        submission.passed_tests = 0
        submission.save()
        record_submission_progress(submission)

        self.assertIsNone(GroupGoal.objects.get(pk=goal_id).completed_at)

    def test_expired_goal_is_not_completed_and_frees_a_slot(self):
        goal_id = self.create(target_count=1).data["id"]
        GroupGoal.objects.filter(pk=goal_id).update(
            deadline=timezone.localdate() - timedelta(days=1)
        )

        self.solve(self.kyle, self.questions[0])
        from social.services import check_group_goals
        check_group_goals(self.kyle)

        self.assertIsNone(GroupGoal.objects.get(pk=goal_id).completed_at)
        self.assertEqual(self.goals()[0]["status"], "EXPIRED")
        for _ in range(GroupGoal.MAX_ACTIVE_PER_GROUP):
            self.assertEqual(self.create().status_code, 201)

    # --- deletion & auth ----------------------------------------------------

    def test_only_creator_can_delete(self):
        goal_id = self.create().data["id"]

        self.as_user(self.alan)
        self.assertEqual(self.client.delete(f"/api/social/group/goals/{goal_id}/").status_code, 403)
        self.as_user(self.outsider)
        self.assertEqual(self.client.delete(f"/api/social/group/goals/{goal_id}/").status_code, 403)
        self.assertTrue(GroupGoal.objects.filter(pk=goal_id).exists())

        self.as_user(self.kyle)
        self.assertEqual(self.client.delete(f"/api/social/group/goals/{goal_id}/").status_code, 204)
        self.assertFalse(GroupGoal.objects.exists())

    def test_can_delete_flag(self):
        self.create()
        self.assertTrue(self.goals(self.kyle)[0]["can_delete"])
        self.assertFalse(self.goals(self.alan)[0]["can_delete"])

    def test_goal_endpoints_require_login(self):
        self.client.force_authenticate(user=None)
        self.assertEqual(self.client.get("/api/social/group/goals/").status_code, 403)
        self.assertEqual(self.client.post("/api/social/group/goals/", {}).status_code, 403)
