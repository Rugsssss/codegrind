from django.conf import settings
from django.db import models


class FriendRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_friend_requests",
    )

    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_friend_requests",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    responded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["sender", "receiver"],
                name="unique_friend_request_direction",
            ),
            models.CheckConstraint(
                condition=~models.Q(
                    sender=models.F("receiver")
                ),
                name="prevent_self_friend_request",
            ),
        ]

    def __str__(self):
        return (
            f"{self.sender} -> "
            f"{self.receiver} "
            f"({self.status})"
        )

class StudyGroup(models.Model):
    MAX_MEMBERS = 4

    name = models.CharField(
        max_length=60,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_groups",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    class Status(models.TextChoices):
        INVITED = "INVITED", "Invited"
        ACTIVE = "ACTIVE", "Active"

    group = models.ForeignKey(
        StudyGroup,
        on_delete=models.CASCADE,
        related_name="memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="group_memberships",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.INVITED,
    )

    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["group", "user"],
                name="unique_group_membership",
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status="ACTIVE"),
                name="one_active_group_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.user} in {self.group} ({self.status})"


class GroupGoal(models.Model):
    """A shared target for a study group, e.g. "solve 10 medium questions
    by Friday". Progress is derived from members' first full solves
    (progress.UserQuestionProgress) made while the goal is open."""

    MAX_TARGET = 50
    MAX_ACTIVE_PER_GROUP = 3

    group = models.ForeignKey(
        StudyGroup,
        on_delete=models.CASCADE,
        related_name="goals",
    )

    title = models.CharField(
        max_length=80,
    )

    target_count = models.PositiveSmallIntegerField()

    # Blank = any difficulty; otherwise a questions.Question.Difficulty value.
    difficulty = models.CharField(
        max_length=10,
        blank=True,
    )

    deadline = models.DateField(
        null=True,
        blank=True,
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="+",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    def __str__(self):
        return f"{self.group}: {self.title}"


class Notification(models.Model):
    class NotificationType(models.TextChoices):
        FRIEND_REQUEST = (
            "FRIEND_REQUEST",
            "Friend Request",
        )

        FRIEND_ACCEPTED = (
            "FRIEND_ACCEPTED",
            "Friend Accepted",
        )

        FRIEND_REJECTED = (
            "FRIEND_REJECTED",
            "Friend Rejected",
        )

        GROUP_INVITE = (
            "GROUP_INVITE",
            "Group Invitation",
        )
        
        GROUP_INVITE_ACCEPTED = (
            "GROUP_INVITE_ACCEPTED",
            "Group Invite Accepted",
        )

        GROUP_INVITE_REJECTED = (
            "GROUP_INVITE_REJECTED",
            "Group Invite Rejected",
        )

        GROUP_GOAL_CREATED = (
            "GROUP_GOAL_CREATED",
            "Group Goal Created",
        )

        GROUP_GOAL_COMPLETED = (
            "GROUP_GOAL_COMPLETED",
            "Group Goal Completed",
        )

        BADGE_EARNED = (
            "BADGE_EARNED",
            "Badge Earned",
        )

        LEVEL_UP = (
            "LEVEL_UP",
            "Level Up",
        )

        STREAK_MILESTONE = (
            "STREAK_MILESTONE",
            "Streak Milestone",
        )

        QUESTION_SOLVED = (
            "QUESTION_SOLVED",
            "Question Solved",
        )

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )

    notification_type = models.CharField(
        max_length=50,
        choices=NotificationType.choices,
    )

    title = models.CharField(
        max_length=255,
    )

    message = models.TextField()

    is_read = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["-created_at"]