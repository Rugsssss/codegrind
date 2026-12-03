import base64
import time

import qrcode
import qrcode.image.svg
from django.contrib.auth import get_user_model, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django_otp.plugins.otp_totp.models import TOTPDevice

from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from progress.badges import grant as grant_badge

from . import lockout, presence
from .serializers import (
    UserLoginSerializer,
    UserProfileSerializer,
    UserRegistrationSerializer,
)

from questions.models import Company
from .onboarding import (
    EXPERIENCE_LEVELS,
    PREFERRED_LANGUAGES,
)


User = get_user_model()

# How long a password-verified user has to enter their MFA code.
MFA_PENDING_SECONDS = 5 * 60


def _user_payload(user):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
    }


def _locked_response():
    return Response(
        {"detail": lockout.LOCKED_MESSAGE},
        status=status.HTTP_429_TOO_MANY_REQUESTS,
    )


def _confirmed_device(user):
    return TOTPDevice.objects.filter(user=user, confirmed=True).first()


class CsrfView(APIView):
    """Sets the csrftoken cookie so logged-out pages can POST (login/register)."""

    permission_classes = [AllowAny]

    @method_decorator(ensure_csrf_cookie)
    def get(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


# DRF only enforces CSRF for already-authenticated sessions, so the
# logged-out endpoints opt in explicitly (prevents login CSRF).
@method_decorator(csrf_protect, name="dispatch")
class UserRegistrationView(generics.CreateAPIView):
    serializer_class = UserRegistrationSerializer
    permission_classes = [AllowAny]


@method_decorator(csrf_protect, name="dispatch")
class UserLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = str(request.data.get("username", ""))

        if lockout.is_locked("login", username):
            return _locked_response()

        serializer = UserLoginSerializer(data=request.data)

        if not serializer.is_valid():
            lockout.record_failure("login", username)
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST,
            )

        lockout.reset("login", username)
        user = serializer.validated_data["user"]

        if _confirmed_device(user):
            # Password is right but the session stays anonymous until
            # the TOTP code is verified, so no protected API is reachable.
            logout(request)
            request.session["mfa_user_id"] = user.id
            request.session["mfa_expires"] = time.time() + MFA_PENDING_SECONDS
            return Response(
                {"mfa_required": True},
                status=status.HTTP_200_OK,
            )

        login(request, user)
        get_token(request)  # primes the csrftoken cookie for subsequent POSTs/PATCHes

        return Response(
            _user_payload(user),
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_protect, name="dispatch")
class MfaVerifyLoginView(APIView):
    """Second login step: exchange a valid TOTP code for a real session."""

    permission_classes = [AllowAny]

    def post(self, request):
        user_id = request.session.get("mfa_user_id")
        expires = request.session.get("mfa_expires", 0)

        if not user_id or time.time() > expires:
            request.session.pop("mfa_user_id", None)
            request.session.pop("mfa_expires", None)
            return Response(
                {"detail": "Your sign-in expired. Please log in again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if lockout.is_locked("mfa", user_id):
            return _locked_response()

        user = User.objects.filter(pk=user_id, is_active=True).first()
        device = user and _confirmed_device(user)

        if not device or not device.verify_token(request.data.get("code", "")):
            lockout.record_failure("mfa", user_id)
            return Response(
                {"code": ["Invalid or expired code."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lockout.reset("mfa", user_id)
        del request.session["mfa_user_id"]
        del request.session["mfa_expires"]
        login(
            request,
            user,
            backend="django.contrib.auth.backends.ModelBackend",
        )  # login() also rotates the session key (prevents session fixation)
        get_token(request)

        return Response(
            _user_payload(user),
            status=status.HTTP_200_OK,
        )


class MfaStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {"enabled": _confirmed_device(request.user) is not None}
        )


class MfaSetupView(APIView):
    """Start enrolment: create an unconfirmed device and return its QR code."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if _confirmed_device(request.user):
            return Response(
                {"detail": "MFA is already enabled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        TOTPDevice.objects.filter(
            user=request.user, confirmed=False
        ).delete()

        device = TOTPDevice.objects.create(
            user=request.user,
            name="Authenticator app",
            confirmed=False,
        )

        qr_svg = qrcode.make(
            device.config_url,
            image_factory=qrcode.image.svg.SvgPathImage,
        ).to_string(encoding="unicode")

        return Response(
            {
                "otpauth_url": device.config_url,
                "secret": base64.b32encode(device.bin_key).decode(),
                "qr_svg": qr_svg,
            }
        )


class MfaEnableView(APIView):
    """Finish enrolment: MFA only turns on once a code from the app checks out."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if lockout.is_locked("mfa", request.user.id):
            return _locked_response()

        device = TOTPDevice.objects.filter(
            user=request.user, confirmed=False
        ).first()

        if device is None:
            return Response(
                {"detail": "Start MFA setup first."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not device.verify_token(request.data.get("code", "")):
            lockout.record_failure("mfa", request.user.id)
            return Response(
                {"code": ["Invalid or expired code."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lockout.reset("mfa", request.user.id)
        device.confirmed = True
        device.save(update_fields=["confirmed"])
        grant_badge(request.user, "LOCKED_IN")

        return Response({"enabled": True})


class MfaDisableView(APIView):
    """Turning MFA off needs both the password and a current code."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if lockout.is_locked("mfa", request.user.id):
            return _locked_response()

        device = _confirmed_device(request.user)

        if device is None:
            return Response(
                {"detail": "MFA is not enabled."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not request.user.check_password(
            request.data.get("password", "")
        ) or not device.verify_token(request.data.get("code", "")):
            lockout.record_failure("mfa", request.user.id)
            return Response(
                {"detail": "Incorrect password or code."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        lockout.reset("mfa", request.user.id)
        TOTPDevice.objects.filter(user=request.user).delete()

        return Response({"enabled": False})


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    def patch(self, request):
        serializer = UserProfileSerializer(
            request.user,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        was_visible = request.user.show_online
        serializer.save()

        if request.user.show_online != was_visible:
            # Friends' dots update instantly when someone (un)hides.
            presence.broadcast(request.user)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class UserLogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout(request)

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )

class OnboardingOptionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        companies = Company.objects.order_by(
            "name"
        ).values(
            "id",
            "name",
        )

        return Response(
            {
                "companies": list(companies),
                "experience_levels": EXPERIENCE_LEVELS,
                "preferred_languages": PREFERRED_LANGUAGES,
            },
            status=status.HTTP_200_OK,
        )