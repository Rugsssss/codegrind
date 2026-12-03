from django.contrib.auth import get_user_model
from django.urls import reverse

from rest_framework import status
from django.test import TransactionTestCase
from rest_framework.test import APITestCase


User = get_user_model()


class UserAuthenticationTests(APITestCase):

    def test_user_can_register(self):
        data = {
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "TestPassword123!",
            "target_company": "Google",
            "experience_level": "ENTRY",
            "preferred_language": "python",
        }

        response = self.client.post(
            reverse("register"),
            data,
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        user = User.objects.get(username="newuser")

        self.assertEqual(
            user.email,
            "newuser@example.com",
        )

        self.assertTrue(
            user.check_password("TestPassword123!")
        )

        self.assertNotIn(
            "password",
            response.data,
        )

    def test_current_user_requires_authentication(self):
        response = self.client.get(
            reverse("current-user")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_user_can_login_and_access_current_user(self):
        User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="TestPassword123!",
        )

        login_response = self.client.post(
            reverse("login"),
            {
                "username": "testuser",
                "password": "TestPassword123!",
            },
            format="json",
        )

        self.assertEqual(
            login_response.status_code,
            status.HTTP_200_OK,
        )

        current_user_response = self.client.get(
            reverse("current-user")
        )

        self.assertEqual(
            current_user_response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            current_user_response.data["username"],
            "testuser",
        )

    def test_login_rejects_invalid_credentials(self):
        User.objects.create_user(
            username="testuser",
            email="testuser@example.com",
            password="TestPassword123!",
        )

        response = self.client.post(
            reverse("login"),
            {
                "username": "testuser",
                "password": "WrongPassword123!",
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )


# ---------------------------------------------------------------------------
# Authentication security: password rules, session timeout, lockout, MFA, CSRF
# ---------------------------------------------------------------------------

import base64
import time
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework.test import APIClient

from questions.models import Company
from users import lockout


PASSWORD = "TestPassword123!"


def totp_code(device, offset=0):
    """The code an authenticator app would show `offset` seconds from now."""
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time.time() + offset
    return f"{totp.token():06d}"


def wrong_code(device):
    """A six-digit code that no nearby time window accepts."""
    valid = {totp_code(device, offset) for offset in (-60, -30, 0, 30, 60)}
    return next(f"{n:06d}" for n in range(1_000_000) if f"{n:06d}" not in valid)


class SecurityTestCase(APITestCase):
    def setUp(self):
        cache.clear()  # lockout counters live in the cache
        self.user = User.objects.create_user(
            username="secureuser",
            email="secureuser@example.com",
            password=PASSWORD,
        )

    def login(self, username="secureuser", password=PASSWORD):
        return self.client.post(
            reverse("login"),
            {"username": username, "password": password},
            format="json",
        )

    def enable_mfa(self, user=None):
        return TOTPDevice.objects.create(
            user=user or self.user, name="test", confirmed=True
        )

    def verify(self, code):
        return self.client.post(
            reverse("mfa-verify-login"), {"code": code}, format="json"
        )


class PasswordPolicyTests(SecurityTestCase):
    def register(self, password, username="brandnew"):
        return self.client.post(
            reverse("register"),
            {
                "username": username,
                "email": f"{username}@example.com",
                "password": password,
            },
            format="json",
        )

    def test_strong_password_registers(self):
        response = self.register("Grind!ng2026x")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_weak_passwords_are_rejected_by_backend(self):
        weak = {
            "short": "Ab1!",
            "lowercase only": "abcdefghij",
            "numeric only": "1234567890",
            "no special character": "Abcdefgh12",
            "no uppercase": "abcdefg1!",
            "common password": "Password1!",
        }

        for label, password in weak.items():
            with self.subTest(label):
                response = self.register(password)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("password", response.data)

        self.assertFalse(User.objects.filter(username="brandnew").exists())

    def test_password_similar_to_username_is_rejected(self):
        response = self.register("Trickyusername1!", username="trickyusername")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_error_lists_missing_rules(self):
        response = self.register("abcdefghijk")
        message = " ".join(response.data["password"])
        self.assertIn("uppercase", message)
        self.assertIn("special character", message)


class SessionTests(SecurityTestCase):
    def test_logout_invalidates_the_session(self):
        self.login()
        old_session = self.client.cookies["sessionid"].value

        self.client.post(reverse("logout"))

        self.client.cookies["sessionid"] = old_session
        response = self.client.get(reverse("current-user"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_session_expires_after_30_minutes_of_inactivity(self):
        start = timezone.now()

        with mock.patch("django.utils.timezone.now", return_value=start):
            self.login()

        with mock.patch(
            "django.utils.timezone.now",
            return_value=start + timedelta(minutes=31),
        ):
            response = self.client.get(reverse("current-user"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_activity_keeps_the_session_alive(self):
        start = timezone.now()

        with mock.patch("django.utils.timezone.now", return_value=start):
            self.login()

        # 75 minutes after login, but never 30 minutes without a request.
        for minutes in (25, 50, 75):
            with mock.patch(
                "django.utils.timezone.now",
                return_value=start + timedelta(minutes=minutes),
            ):
                response = self.client.get(reverse("current-user"))

            self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_http_basic_auth_is_not_accepted(self):
        # Would otherwise let a client skip the MFA step entirely.
        credentials = base64.b64encode(f"secureuser:{PASSWORD}".encode()).decode()
        response = self.client.get(
            reverse("current-user"),
            HTTP_AUTHORIZATION=f"Basic {credentials}",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class LoginLockoutTests(SecurityTestCase):
    def test_locks_out_after_five_failures_even_with_right_password(self):
        for _ in range(lockout.MAX_FAILURES):
            self.assertEqual(
                self.login(password="WrongPassword1!").status_code,
                status.HTTP_400_BAD_REQUEST,
            )

        response = self.login()
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(response.data["detail"], lockout.LOCKED_MESSAGE)

    def test_unknown_usernames_lock_out_the_same_way(self):
        for _ in range(lockout.MAX_FAILURES):
            self.login(username="nobody-here")

        response = self.login(username="nobody-here")
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_lockout_is_per_username_and_lifts_after_window(self):
        for _ in range(lockout.MAX_FAILURES):
            self.login(password="WrongPassword1!")

        other = User.objects.create_user(
            username="otheruser", email="o@example.com", password=PASSWORD
        )
        self.assertEqual(self.login(username=other.username).status_code, 200)

        cache.clear()  # stands in for the 15-minute cache expiry
        self.assertEqual(self.login().status_code, status.HTTP_200_OK)

    def test_success_resets_the_failure_count(self):
        for _ in range(lockout.MAX_FAILURES - 1):
            self.login(password="WrongPassword1!")
        self.login()
        self.client.post(reverse("logout"))

        for _ in range(lockout.MAX_FAILURES - 1):
            self.login(password="WrongPassword1!")
        self.assertEqual(self.login().status_code, status.HTTP_200_OK)


class MfaEnrolmentTests(SecurityTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def status_enabled(self):
        return self.client.get(reverse("mfa-status")).data["enabled"]

    def test_setup_returns_qr_and_secret_but_does_not_enable(self):
        response = self.client.post(reverse("mfa-setup"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["otpauth_url"].startswith("otpauth://totp/"))
        self.assertIn("<svg", response.data["qr_svg"])
        self.assertTrue(response.data["secret"])
        self.assertFalse(self.status_enabled())

    def test_enable_requires_a_valid_code(self):
        self.client.post(reverse("mfa-setup"))
        device = TOTPDevice.objects.get(user=self.user)

        bad = self.client.post(
            reverse("mfa-enable"), {"code": wrong_code(device)}, format="json"
        )
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(self.status_enabled())

        good = self.client.post(
            reverse("mfa-enable"), {"code": totp_code(device)}, format="json"
        )
        self.assertEqual(good.status_code, status.HTTP_200_OK)
        self.assertTrue(self.status_enabled())

    def test_enable_without_setup_fails(self):
        response = self.client.post(
            reverse("mfa-enable"), {"code": "123456"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profile_never_exposes_the_secret(self):
        self.client.post(reverse("mfa-setup"))
        body = str(self.client.get(reverse("current-user")).data).lower()
        self.assertNotIn("secret", body)
        self.assertNotIn("otpauth", body)

    def test_disable_requires_password_and_code(self):
        device = self.enable_mfa()

        wrong_password = self.client.post(
            reverse("mfa-disable"),
            {"password": "nope", "code": totp_code(device)},
            format="json",
        )
        self.assertEqual(wrong_password.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(self.status_enabled())

        ok = self.client.post(
            reverse("mfa-disable"),
            {"password": PASSWORD, "code": totp_code(device)},
            format="json",
        )
        self.assertEqual(ok.status_code, status.HTTP_200_OK)
        self.assertFalse(self.status_enabled())

    def test_endpoints_require_login(self):
        self.client.logout()
        for name in ("mfa-status", "mfa-setup", "mfa-enable", "mfa-disable"):
            with self.subTest(name):
                method = self.client.get if name == "mfa-status" else self.client.post
                self.assertEqual(method(reverse(name)).status_code, 403)


class MfaLoginTests(SecurityTestCase):
    def setUp(self):
        super().setUp()
        self.device = self.enable_mfa()

    def test_accounts_without_mfa_log_in_directly(self):
        self.device.delete()
        response = self.login()
        self.assertEqual(response.data["username"], "secureuser")
        self.assertNotIn("mfa_required", response.data)

    def test_password_alone_does_not_grant_access(self):
        response = self.login()

        self.assertEqual(response.data, {"mfa_required": True})
        for url in (
            reverse("current-user"),
            reverse("mfa-status"),
            "/api/progress/me/",
            "/api/questions/",
            "/api/social/notifications/",
        ):
            with self.subTest(url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_correct_code_completes_login(self):
        self.login()
        response = self.verify(totp_code(self.device))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["username"], "secureuser")
        self.assertEqual(self.client.get(reverse("current-user")).status_code, 200)

    def test_incorrect_code_fails(self):
        self.login()
        response = self.verify(wrong_code(self.device))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(reverse("current-user")).status_code, 403)

    def test_expired_code_fails(self):
        self.login()
        response = self.verify(totp_code(self.device, offset=-5 * 60))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_replayed_code_fails(self):
        code = totp_code(self.device)
        self.login()
        self.assertEqual(self.verify(code).status_code, status.HTTP_200_OK)
        self.client.post(reverse("logout"))

        self.login()
        self.assertEqual(self.verify(code).status_code, status.HTTP_400_BAD_REQUEST)

    def test_repeated_guessing_locks_out(self):
        self.login()
        for _ in range(lockout.MAX_FAILURES):
            self.verify(wrong_code(self.device))

        response = self.verify(totp_code(self.device))
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(self.client.get(reverse("current-user")).status_code, 403)

    def test_code_without_password_step_fails(self):
        response = self.verify(totp_code(self.device))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_pending_challenge_expires_after_five_minutes(self):
        self.login()
        later = time.time() + 6 * 60

        with mock.patch("users.views.time") as fake_time:
            fake_time.time.return_value = later
            response = self.verify(totp_code(self.device))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.get(reverse("current-user")).status_code, 403)

    def test_reset_mfa_command_removes_devices(self):
        call_command("reset_mfa", "secureuser", stdout=StringIO())
        self.assertFalse(TOTPDevice.objects.filter(user=self.user).exists())
        self.assertEqual(self.login().data["username"], "secureuser")


class CsrfTests(SecurityTestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient(enforce_csrf_checks=True)

    def test_login_without_csrf_token_is_rejected(self):
        response = self.login()
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_login_with_csrf_token_succeeds(self):
        self.client.get(reverse("csrf"))
        token = self.client.cookies["csrftoken"].value

        response = self.client.post(
            reverse("login"),
            {"username": "secureuser", "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_register_and_mfa_verify_require_csrf_token(self):
        for name in ("register", "mfa-verify-login"):
            with self.subTest(name):
                response = self.client.post(reverse(name), {}, format="json")
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

class ProfileAndOnboardingTests(SecurityTestCase):
    def setUp(self):
        super().setUp()
        Company.objects.get_or_create(name="Atlassian")
        self.client.force_login(self.user)

    def patch(self, data):
        return self.client.patch(reverse("current-user"), data, format="json")

    def test_valid_onboarding_choices_are_saved(self):
        response = self.patch(
            {
                "target_company": "Atlassian",
                "experience_level": "ENTRY",
                "preferred_language": "python",
            }
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.user.refresh_from_db()
        self.assertEqual(self.user.target_company, "Atlassian")
        self.assertEqual(self.user.experience_level, "ENTRY")
        self.assertEqual(self.user.preferred_language, "python")

    def test_unsupported_onboarding_choices_are_rejected(self):
        for field, value in (
            ("target_company", "Not A Real Company"),
            ("experience_level", "WIZARD"),
            ("preferred_language", "cobol"),
        ):
            with self.subTest(field):
                response = self.patch({field: value})
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn(field, response.data)

    def test_username_and_email_cannot_be_changed_via_profile(self):
        self.patch({"username": "hijacked", "email": "hijacked@example.com"})

        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "secureuser")
        self.assertEqual(self.user.email, "secureuser@example.com")

    def test_registration_rejects_unsupported_onboarding_choices(self):
        self.client.logout()
        response = self.client.post(
            reverse("register"),
            {
                "username": "newbie",
                "email": "newbie@example.com",
                "password": "Grind!ng2026x",
                "experience_level": "WIZARD",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="newbie").exists())

    def test_duplicate_email_is_rejected(self):
        self.client.logout()
        response = self.client.post(
            reverse("register"),
            {
                "username": "copycat",
                "email": "secureuser@example.com",
                "password": "Grind!ng2026x",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_onboarding_options_lists_choices(self):
        response = self.client.get(reverse("onboarding-options"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn({"id": mock.ANY, "name": "Atlassian"}, response.data["companies"])
        self.assertTrue(response.data["experience_levels"])
        self.assertTrue(response.data["preferred_languages"])

    def test_profile_endpoints_require_login(self):
        self.client.logout()

        for method, name in (
            ("get", "current-user"),
            ("patch", "current-user"),
            ("get", "onboarding-options"),
            ("post", "logout"),
        ):
            with self.subTest(f"{method} {name}"):
                response = getattr(self.client, method)(reverse(name))
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_login_response_never_includes_password(self):
        self.client.logout()
        body = str(self.login().data).lower()
        self.assertNotIn("password", body)
        self.assertNotIn(PASSWORD.lower(), body)


class SeedDemoCommandTests(APITestCase):
    def setUp(self):
        cache.clear()

    def test_seed_creates_a_usable_social_demo(self):
        from social.models import FriendRequest, GroupMembership, Notification
        from users.management.commands.seed_demo import DEMO_PASSWORD

        call_command("seed_demo", stdout=StringIO())

        alex = User.objects.get(username="demo_alex")
        self.assertEqual(alex.progress.total_xp, 420)
        self.assertTrue(
            FriendRequest.objects.filter(
                receiver=alex, status=FriendRequest.Status.PENDING
            ).exists()
        )
        self.assertEqual(
            GroupMembership.objects.filter(status=GroupMembership.Status.ACTIVE).count(), 2
        )
        self.assertTrue(Notification.objects.filter(recipient=alex).exists())

        response = self.client.post(
            reverse("login"),
            {"username": "demo_alex", "password": DEMO_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_seed_is_idempotent_and_reset_recreates(self):
        call_command("seed_demo", stdout=StringIO())
        out = StringIO()
        call_command("seed_demo", stdout=out)
        self.assertIn("already exist", out.getvalue())
        self.assertEqual(User.objects.filter(username__startswith="demo_").count(), 4)

        call_command("seed_demo", "--reset", stdout=StringIO())
        self.assertEqual(User.objects.filter(username__startswith="demo_").count(), 4)


class ApiExceptionHandlerTests(APITestCase):
    """codegrind.exceptions: unexpected errors become a logged, generic 500."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="erroruser", email="error@example.com", password=PASSWORD
        )
        self.client.force_login(self.user)

    def test_unexpected_error_returns_generic_json_without_internals(self):
        with mock.patch(
            "users.views.UserProfileSerializer",
            side_effect=RuntimeError("password=hunter2 at db.internal:5432"),
        ), self.assertLogs("codegrind", level="ERROR") as logs:
            response = self.client.get(reverse("current-user"))

        self.assertEqual(response.status_code, status.HTTP_500_INTERNAL_SERVER_ERROR)
        self.assertEqual(
            response.json(),
            {"detail": "Something went wrong on our side. Please try again."},
        )
        self.assertNotIn("hunter2", response.content.decode())
        self.assertIn("CurrentUserView", logs.output[0])

    def test_expected_api_errors_are_unchanged(self):
        self.client.logout()
        response = self.client.get(reverse("current-user"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("credentials", response.json()["detail"])


class PresenceTests(APITestCase):
    """Friends' online status: socket bookkeeping, privacy, and what the REST
    API reports. The WebSocket flow itself is in PresenceSocketTests."""

    def setUp(self):
        from social.models import FriendRequest
        from users import presence

        cache.clear()
        presence.reset()
        self.addCleanup(presence.reset)
        self.presence = presence
        self.me = User.objects.create_user(username="presence_me", email="pm@example.com", password=PASSWORD)
        self.friend = User.objects.create_user(username="presence_pal", email="pp@example.com", password=PASSWORD)
        FriendRequest.objects.create(
            sender=self.me, receiver=self.friend, status=FriendRequest.Status.ACCEPTED
        )

    def test_requests_record_last_seen_at_most_once_a_minute(self):
        self.client.force_login(self.friend)
        start = timezone.now()

        with mock.patch("django.utils.timezone.now", return_value=start):
            self.client.get(reverse("current-user"))
        self.friend.refresh_from_db()
        self.assertEqual(self.friend.last_seen, start)

        with mock.patch("django.utils.timezone.now", return_value=start + timedelta(seconds=30)):
            self.client.get(reverse("current-user"))
        self.friend.refresh_from_db()
        self.assertEqual(self.friend.last_seen, start)  # not rewritten within a minute

        with mock.patch("django.utils.timezone.now", return_value=start + timedelta(seconds=90)):
            self.client.get(reverse("current-user"))
        self.friend.refresh_from_db()
        self.assertEqual(self.friend.last_seen, start + timedelta(seconds=90))

    def test_online_while_any_tab_is_open(self):
        self.assertTrue(self.presence.connected(self.friend.id))   # first tab: came online
        self.assertFalse(self.presence.connected(self.friend.id))  # second tab
        self.assertTrue(self.presence.is_online(self.friend))

        self.assertFalse(self.presence.disconnected(self.friend.id))  # one tab left
        self.assertTrue(self.presence.is_online(self.friend))
        self.assertTrue(self.presence.disconnected(self.friend.id))   # last tab: went offline
        self.assertFalse(self.presence.is_online(self.friend))

    def test_appear_offline_hides_status_and_last_seen(self):
        self.presence.connected(self.friend.id)
        self.friend.last_seen = timezone.now()
        self.friend.show_online = False
        self.assertFalse(self.presence.is_online(self.friend))
        self.assertIsNone(self.presence.visible_last_seen(self.friend))

    def test_audience_is_friends_and_group_members(self):
        from social.services import accept_group_invite, create_group, invite_to_group

        stranger = User.objects.create_user(username="presence_stranger", email="ps@example.com", password=PASSWORD)
        self.assertEqual(self.presence.audience_ids(self.me), {self.friend.id})
        self.assertNotIn(stranger.id, self.presence.audience_ids(self.me))

        create_group(self.me, "Room")
        accept_group_invite(invite_to_group(self.me, self.friend), self.friend)
        self.assertEqual(self.presence.audience_ids(self.friend), {self.me.id})

    def friend_row(self):
        self.client.force_login(self.me)
        return next(f for f in self.client.get("/api/social/friends/").data if f["username"] == "presence_pal")

    def test_friend_list_reports_live_status_and_last_seen(self):
        self.assertFalse(self.friend_row()["is_online"])

        self.presence.connected(self.friend.id)
        self.assertTrue(self.friend_row()["is_online"])

        self.presence.disconnected(self.friend.id)
        User.objects.filter(pk=self.friend.pk).update(last_seen=timezone.now())
        row = self.friend_row()
        self.assertFalse(row["is_online"])
        self.assertIsNotNone(row["last_seen"])

    def test_presence_is_not_shared_on_the_global_leaderboard(self):
        self.presence.connected(self.friend.id)
        self.client.force_login(self.me)

        friends = {r["username"]: r for r in self.client.get("/api/social/leaderboard/?scope=friends").data}
        world = {r["username"]: r for r in self.client.get("/api/social/leaderboard/?scope=global").data}

        self.assertTrue(friends["presence_pal"]["is_online"])
        self.assertFalse(world["presence_pal"]["is_online"])

    def test_toggling_appear_offline_broadcasts_to_friends(self):
        self.client.force_login(self.friend)
        with mock.patch("users.views.presence.broadcast") as broadcast:
            response = self.client.patch(reverse("current-user"), {"show_online": False}, format="json")
            self.client.patch(reverse("current-user"), {"target_company": ""}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["show_online"])
        broadcast.assert_called_once()  # only the visibility change, not other edits


class PresenceSocketTests(TransactionTestCase):
    """The real WebSocket flow through Channels' test communicator."""

    def setUp(self):
        from social.models import FriendRequest
        from users import presence

        presence.reset()
        self.addCleanup(presence.reset)
        self.me = User.objects.create_user(username="ws_me", email="wm@example.com", password=PASSWORD)
        self.friend = User.objects.create_user(username="ws_pal", email="wp@example.com", password=PASSWORD)
        self.stranger = User.objects.create_user(username="ws_stranger", email="ws@example.com", password=PASSWORD)
        FriendRequest.objects.create(
            sender=self.me, receiver=self.friend, status=FriendRequest.Status.ACCEPTED
        )

    async def socket(self, user):
        from channels.testing import WebsocketCommunicator
        from users.consumers import PresenceConsumer

        communicator = WebsocketCommunicator(PresenceConsumer.as_asgi(), "/ws/presence/")
        communicator.scope["user"] = user
        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        return communicator

    async def test_anonymous_sockets_are_rejected(self):
        from channels.testing import WebsocketCommunicator
        from django.contrib.auth.models import AnonymousUser
        from users.consumers import PresenceConsumer

        communicator = WebsocketCommunicator(PresenceConsumer.as_asgi(), "/ws/presence/")
        communicator.scope["user"] = AnonymousUser()
        connected, code = await communicator.connect()
        self.assertFalse(connected)
        self.assertEqual(code, 4401)

    async def test_snapshot_then_live_online_and_offline(self):
        me = await self.socket(self.me)
        snapshot = await me.receive_json_from()
        self.assertEqual(snapshot["type"], "snapshot")
        self.assertEqual([(u["username"], u["online"]) for u in snapshot["users"]], [("ws_pal", False)])

        pal = await self.socket(self.friend)
        await pal.receive_json_from()  # pal's own snapshot

        update = await me.receive_json_from()
        self.assertEqual((update["type"], update["username"], update["online"]), ("presence", "ws_pal", True))

        await pal.disconnect()
        update = await me.receive_json_from()
        self.assertEqual((update["username"], update["online"]), ("ws_pal", False))
        self.assertIsNotNone(update["last_seen"])  # stamped on disconnect

        await me.disconnect()

    async def test_second_tab_does_not_re_announce(self):
        me = await self.socket(self.me)
        await me.receive_json_from()
        tab1 = await self.socket(self.friend)
        await tab1.receive_json_from()
        await me.receive_json_from()  # online

        tab2 = await self.socket(self.friend)
        await tab2.receive_json_from()
        await tab2.disconnect()
        self.assertTrue(await me.receive_nothing(timeout=0.3))  # still online via tab1

        await tab1.disconnect()
        self.assertFalse((await me.receive_json_from())["online"])
        await me.disconnect()

    async def test_strangers_hear_nothing(self):
        stranger = await self.socket(self.stranger)
        self.assertEqual((await stranger.receive_json_from())["users"], [])

        pal = await self.socket(self.friend)
        await pal.receive_json_from()
        self.assertTrue(await stranger.receive_nothing(timeout=0.3))

        await pal.disconnect()
        await stranger.disconnect()

    async def test_appear_offline_users_show_as_offline(self):
        from channels.db import database_sync_to_async

        await database_sync_to_async(
            lambda: User.objects.filter(pk=self.friend.pk).update(show_online=False)
        )()
        me = await self.socket(self.me)
        await me.receive_json_from()

        pal = await self.socket(self.friend)
        await pal.receive_json_from()
        update = await me.receive_json_from()
        self.assertFalse(update["online"])
        self.assertIsNone(update["last_seen"])

        await pal.disconnect()
        await me.disconnect()

    async def test_refresh_returns_a_new_snapshot(self):
        me = await self.socket(self.me)
        await me.receive_json_from()
        await me.send_json_to({"type": "refresh"})
        self.assertEqual((await me.receive_json_from())["type"], "snapshot")
        await me.disconnect()
