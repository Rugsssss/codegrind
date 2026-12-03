from rest_framework import serializers

from .models import UserProgress


class UserProgressSerializer(serializers.ModelSerializer):
    questions_solved = serializers.IntegerField(
        read_only=True,
    )

    questions_attempted = serializers.IntegerField(
        read_only=True,
    )

    total_questions = serializers.IntegerField(
        read_only=True,
    )

    class Meta:
        model = UserProgress
        fields = [
            "total_xp",
            "current_streak",
            "longest_streak",
            "last_solved_date",
            "questions_solved",
            "questions_attempted",
            "total_questions",
        ]