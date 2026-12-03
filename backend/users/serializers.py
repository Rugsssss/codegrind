from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import serializers

from questions.models import Company

from .onboarding import (
    VALID_EXPERIENCE_LEVELS,
    VALID_PREFERRED_LANGUAGES,
)


User = get_user_model()


class OnboardingValidationMixin:
    def validate_target_company(self, value):
        if value and not Company.objects.filter(
            name=value
        ).exists():
            raise serializers.ValidationError(
                "Unsupported target company."
            )

        return value

    def validate_experience_level(self, value):
        if (
            value
            and value not in VALID_EXPERIENCE_LEVELS
        ):
            raise serializers.ValidationError(
                "Unsupported experience level."
            )

        return value

    def validate_preferred_language(self, value):
        if (
            value
            and value not in VALID_PREFERRED_LANGUAGES
        ):
            raise serializers.ValidationError(
                "Unsupported preferred language."
            )

        return value


class UserRegistrationSerializer(
    OnboardingValidationMixin,
    serializers.ModelSerializer,
):
    password = serializers.CharField(
        write_only=True,
        min_length=8,
    )

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "password",
            "target_company",
            "experience_level",
            "preferred_language",
        ]

    def validate(self, data):
        # Run AUTH_PASSWORD_VALIDATORS (length, complexity, common, numeric,
        # similarity to username/email) against an unsaved user.
        candidate = User(
            **{k: v for k, v in data.items() if k != "password"}
        )

        try:
            validate_password(data["password"], candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {"password": list(error.messages)}
            )

        return data

    def create(self, validated_data):
        return User.objects.create_user(
            **validated_data
        )


class UserLoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(
        write_only=True,
    )

    def validate(self, data):
        user = authenticate(
            username=data["username"],
            password=data["password"],
        )

        if user is None:
            raise serializers.ValidationError(
                "Invalid username or password."
            )

        data["user"] = user
        return data


class UserProfileSerializer(
    OnboardingValidationMixin,
    serializers.ModelSerializer,
):
    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "target_company",
            "experience_level",
            "preferred_language",
            "show_online",
        ]

        read_only_fields = [
            "id",
            "username",
            "email",
        ]