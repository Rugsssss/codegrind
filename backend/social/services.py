from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from rest_framework.exceptions import PermissionDenied, ValidationError

from progress.models import UserQuestionProgress
from questions.models import Question

from .models import FriendRequest, GroupGoal, GroupMembership, Notification, StudyGroup


def _grant_badge(user, code):
    from progress.badges import grant  # progress.services imports this module

    grant(user, code)


@transaction.atomic
def send_friend_request(sender, receiver):
    if sender == receiver:
        raise ValidationError(
            {
                "detail":
                "You cannot send a friend request to yourself."
            }
        )

    existing = (
        FriendRequest.objects
        .filter(
            Q(
                sender=sender,
                receiver=receiver,
            )
            | Q(
                sender=receiver,
                receiver=sender,
            )
        )
        .first()
    )

    if existing:
        if existing.status == FriendRequest.Status.ACCEPTED:
            raise ValidationError(
                {
                    "detail":
                    "You are already friends."
                }
            )

        if existing.status == FriendRequest.Status.PENDING:
            raise ValidationError(
                {
                    "detail":
                    "A friend request already exists."
                }
            )

        # A rejected request should not permanently
        # prevent these users from connecting later.
        existing.delete()

    # return FriendRequest.objects.create(
    #     sender=sender,
    #     receiver=receiver,
    # )
    friend_request = FriendRequest.objects.create(
        sender=sender,
        receiver=receiver,
    )

    Notification.objects.create(
        recipient=receiver,
        notification_type=Notification.NotificationType.FRIEND_REQUEST,
        title="New Friend Request",
        message=f"{sender.username} sent you a friend request.",
    )

    return friend_request


@transaction.atomic
def accept_friend_request(friend_request, user):
    if friend_request.receiver != user:
        raise ValidationError(
            {
                "detail":
                "Only the receiver can accept this request."
            }
        )

    if friend_request.status != FriendRequest.Status.PENDING:
        raise ValidationError(
            {
                "detail":
                "This friend request is no longer pending."
            }
        )

    friend_request.status = FriendRequest.Status.ACCEPTED
    friend_request.responded_at = timezone.now()

    friend_request.save(
        update_fields=[
            "status",
            "responded_at",
        ]
    )

    for person in (friend_request.sender, friend_request.receiver):
        if len(friend_ids(person)) >= 3:
            _grant_badge(person, "SOCIAL_BUTTERFLY")

    Notification.objects.create(
        recipient=friend_request.sender,
        notification_type=Notification.NotificationType.FRIEND_ACCEPTED,
        title="Friend Request Accepted",
        message=(
            f"{friend_request.receiver.username} "
            "accepted your friend request."
        ),
    )

    return friend_request


@transaction.atomic
def reject_friend_request(friend_request, user):
    if friend_request.receiver != user:
        raise ValidationError(
            {
                "detail":
                "Only the receiver can reject this request."
            }
        )

    if friend_request.status != FriendRequest.Status.PENDING:
        raise ValidationError(
            {
                "detail":
                "This friend request is no longer pending."
            }
        )

    friend_request.status = FriendRequest.Status.REJECTED
    friend_request.responded_at = timezone.now()

    friend_request.save(
        update_fields=[
            "status",
            "responded_at",
        ]
    )

    Notification.objects.create(
        recipient=friend_request.sender,
        notification_type=Notification.NotificationType.FRIEND_REJECTED,
        title="Friend Request Rejected",
        message=(
            f"{friend_request.receiver.username} "
            "declined your friend request."
        ),
    )

    return friend_request


def friend_ids(user):
    relationships = FriendRequest.objects.filter(
        Q(sender=user) | Q(receiver=user),
        status=FriendRequest.Status.ACCEPTED,
    )

    return [
        relationship.receiver.id
        if relationship.sender.id == user.id
        else relationship.sender.id
        for relationship in relationships
    ]


@transaction.atomic
def remove_friend(user, friend_id):
    deleted, _ = FriendRequest.objects.filter(
        Q(sender=user, receiver_id=friend_id)
        | Q(sender_id=friend_id, receiver=user),
        status=FriendRequest.Status.ACCEPTED,
    ).delete()

    if not deleted:
        raise ValidationError(
            {"detail": "You are not friends with this user."}
        )


def active_group(user):
    membership = (
        GroupMembership.objects
        .filter(
            user=user,
            status=GroupMembership.Status.ACTIVE,
        )
        .select_related("group")
        .first()
    )

    return membership.group if membership else None


@transaction.atomic
def create_group(user, name):
    if active_group(user):
        raise ValidationError(
            {"detail": "Leave your current group before creating a new one."}
        )

    group = StudyGroup.objects.create(
        name=name or f"{user.username}'s room",
        created_by=user,
    )

    GroupMembership.objects.create(
        group=group,
        user=user,
        status=GroupMembership.Status.ACTIVE,
    )
    _grant_badge(user, "SQUAD_UP")

    return group


@transaction.atomic
def invite_to_group(inviter, invitee):
    group = active_group(inviter)

    if group is None:
        raise ValidationError(
            {"detail": "Create a group before inviting friends."}
        )

    if invitee.id not in friend_ids(inviter):
        raise ValidationError(
            {"detail": "You can only invite your friends."}
        )

    if active_group(invitee):
        raise ValidationError(
            {"detail": f"{invitee.username} is already in a group."}
        )

    if group.memberships.filter(user=invitee).exists():
        raise ValidationError(
            {"detail": f"{invitee.username} has already been invited."}
        )

    # Pending invites hold a seat, so a group can never overfill.
    if group.memberships.count() >= StudyGroup.MAX_MEMBERS:
        raise ValidationError(
            {"detail": f"Groups are limited to {StudyGroup.MAX_MEMBERS} people."}
        )

    Notification.objects.create(
        recipient=invitee,
        notification_type="GROUP_INVITE",
        title="Group Invitation",
        message=f"{inviter.username} invited you to a study group.",
    )

    return GroupMembership.objects.create(
        group=group,
        user=invitee,
        invited_by=inviter,
    )


def _pending_invite(membership, user):
    if (
        membership.user_id != user.id
        or membership.status != GroupMembership.Status.INVITED
    ):
        raise ValidationError(
            {"detail": "This invite is no longer pending."}
        )


@transaction.atomic
def accept_group_invite(membership, user):
    _pending_invite(membership, user)

    if active_group(user):
        raise ValidationError(
            {"detail": "Leave your current group before joining another."}
        )

    membership.status = GroupMembership.Status.ACTIVE
    membership.save(update_fields=["status"])
    _grant_badge(user, "SQUAD_UP")

    Notification.objects.create(
        recipient=membership.invited_by,
        notification_type=( Notification.NotificationType.GROUP_INVITE_ACCEPTED),
        title="Group Invite Accepted",
        message=f"{user.username} joined your study group.",
    )

    # Free the seats this user was holding in other groups.
    GroupMembership.objects.filter(
        user=user,
        status=GroupMembership.Status.INVITED,
    ).delete()

    return membership.group


@transaction.atomic
def decline_group_invite(membership, user):
    _pending_invite(membership, user)
    Notification.objects.create(
        recipient=membership.invited_by,
        notification_type=( Notification.NotificationType.GROUP_INVITE_REJECTED),
        title="Group Invite Rejected",
        message=f"{user.username} declined your study group invitation.",
    )
    membership.delete()


@transaction.atomic
def leave_group(user):
    group = active_group(user)

    if group is None:
        raise ValidationError(
            {"detail": "You are not in a group."}
        )

    group.memberships.filter(user=user).delete()

    if not group.memberships.filter(
        status=GroupMembership.Status.ACTIVE
    ).exists():
        group.delete()


# ---------------------------------------------------------------------------
# Shared group goals
# ---------------------------------------------------------------------------

def _active_member_ids(group):
    return list(
        group.memberships
        .filter(status=GroupMembership.Status.ACTIVE)
        .values_list("user_id", flat=True)
    )


def _notify_members(group, notification_type, title, message, exclude=None):
    Notification.objects.bulk_create(
        Notification(
            recipient_id=user_id,
            notification_type=notification_type,
            title=title,
            message=message,
        )
        for user_id in _active_member_ids(group)
        if user_id != getattr(exclude, "id", None)
    )


def goal_status(goal):
    if goal.completed_at:
        return "COMPLETED"
    if goal.deadline and goal.deadline < timezone.localdate():
        return "EXPIRED"
    return "ACTIVE"


def goal_progress(goal):
    """Room-scoped progress: first full solves by current members, made
    after the goal was set (and by its deadline / completion), matching
    its difficulty. Returns {"total": int, "members": {user_id: count}}."""
    solves = UserQuestionProgress.objects.filter(
        user_id__in=_active_member_ids(goal.group),
        first_solved_at__gte=goal.created_at,
    )

    if goal.difficulty:
        solves = solves.filter(question__difficulty=goal.difficulty)
    if goal.deadline:
        solves = solves.filter(first_solved_at__date__lte=goal.deadline)
    if goal.completed_at:
        solves = solves.filter(first_solved_at__lte=goal.completed_at)

    per_member = dict(
        solves.values("user_id")
        .annotate(solved=Count("id"))
        .values_list("user_id", "solved")
    )

    return {"total": sum(per_member.values()), "members": per_member}


@transaction.atomic
def create_group_goal(user, title, target_count, difficulty="", deadline=None):
    group = active_group(user)

    if group is None:
        raise ValidationError({"detail": "Join or create a group to set shared goals."})

    try:
        target_count = int(target_count)
    except (TypeError, ValueError):
        raise ValidationError({"target_count": "Enter a whole number."})

    if not 1 <= target_count <= GroupGoal.MAX_TARGET:
        raise ValidationError(
            {"target_count": f"Choose a target between 1 and {GroupGoal.MAX_TARGET}."}
        )

    if difficulty and difficulty not in Question.Difficulty.values:
        raise ValidationError({"difficulty": "Unsupported difficulty."})

    if deadline and deadline < timezone.localdate():
        raise ValidationError({"deadline": "The deadline can't be in the past."})

    active_goals = [g for g in group.goals.all() if goal_status(g) == "ACTIVE"]
    if len(active_goals) >= GroupGoal.MAX_ACTIVE_PER_GROUP:
        raise ValidationError(
            {"detail": f"A group can have at most {GroupGoal.MAX_ACTIVE_PER_GROUP} active goals."}
        )

    label = f"{difficulty.lower()} " if difficulty else ""
    goal = GroupGoal.objects.create(
        group=group,
        title=(title or "").strip()[:80] or f"Solve {target_count} {label}questions",
        target_count=target_count,
        difficulty=difficulty or "",
        deadline=deadline,
        created_by=user,
    )

    _grant_badge(user, "GOAL_SETTER")

    _notify_members(
        group,
        Notification.NotificationType.GROUP_GOAL_CREATED,
        "New Group Goal",
        f"{user.username} set a goal for {group.name}: {goal.title}.",
        exclude=user,
    )

    return goal


def delete_group_goal(user, goal):
    if goal.group != active_group(user):
        raise PermissionDenied("That goal isn't in your group.")
    if goal.created_by_id != user.id:
        raise PermissionDenied("Only the member who set a goal can delete it.")
    goal.delete()


def check_group_goals(user):
    """Called after a first full solve: completes any goal it pushed over
    the line and tells every member."""
    group = active_group(user)
    if group is None:
        return

    for goal in group.goals.filter(completed_at__isnull=True):
        if goal_status(goal) != "ACTIVE":
            continue
        if goal_progress(goal)["total"] >= goal.target_count:
            goal.completed_at = timezone.now()
            goal.save(update_fields=["completed_at"])

            for member_id in _active_member_ids(group):
                _grant_badge(group.memberships.get(user_id=member_id).user, "GOAL_FINISHER")
            _notify_members(
                group,
                Notification.NotificationType.GROUP_GOAL_COMPLETED,
                "Group Goal Reached!",
                f"{group.name} completed \"{goal.title}\". {user.username} landed the final solve.",
            )


def has_active_group_goal(user):
    group = active_group(user)
    return bool(group) and any(
        goal_status(goal) == "ACTIVE"
        for goal in group.goals.filter(completed_at__isnull=True)
    )

