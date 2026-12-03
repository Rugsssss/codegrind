from django.contrib.auth import get_user_model

from rest_framework import serializers

from users.presence import is_online, visible_last_seen

from .models import FriendRequest


User = get_user_model()

from rest_framework import serializers

from .models import Notification


class NotificationSerializer(
    serializers.ModelSerializer
):
    class Meta:
        model = Notification
        fields = [
            "id",
            "title",
            "message",
            "notification_type",
            "is_read",
            "created_at",
        ]


class FriendRequestSerializer(serializers.ModelSerializer):
    sender_username = serializers.CharField(
        source="sender.username",
        read_only=True,
    )

    receiver_username = serializers.CharField(
        source="receiver.username",
        read_only=True,
    )

    class Meta:
        model = FriendRequest
        fields = [
            "id",
            "sender_username",
            "receiver_username",
            "status",
            "created_at",
            "responded_at",
        ]


class SocialUserSerializer(serializers.ModelSerializer):
    total_xp = serializers.IntegerField(
        read_only=True,
    )

    current_streak = serializers.IntegerField(
        read_only=True,
    )

    is_online = serializers.SerializerMethodField()

    last_seen = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "total_xp",
            "current_streak",
            "is_online",
            "last_seen",
        ]

    def get_is_online(self, obj):
        return is_online(obj)

    def get_last_seen(self, obj):
        return visible_last_seen(obj)