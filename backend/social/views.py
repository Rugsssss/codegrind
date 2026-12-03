from django.contrib.auth import get_user_model
from django.db.models import Q, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date

from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import FriendRequest, GroupGoal, GroupMembership, Notification
from .serializers import (
    FriendRequestSerializer,
    NotificationSerializer,
    SocialUserSerializer,
)
from .services import (
    accept_friend_request,
    accept_group_invite,
    active_group,
    create_group,
    create_group_goal,
    decline_group_invite,
    delete_group_goal,
    friend_ids,
    goal_progress,
    goal_status,
    invite_to_group,
    leave_group,
    reject_friend_request,
    remove_friend,
    send_friend_request,
)

from progress.services import level_info
from users.presence import is_online
from questions.models import Submission


User = get_user_model()


def _with_progress(queryset):
    return queryset.annotate(
        total_xp=Coalesce(
            "progress__total_xp",
            Value(0),
        ),
        current_streak=Coalesce(
            "progress__current_streak",
            Value(0),
        ),
    )


class FriendRequestListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        incoming = (
            FriendRequest.objects
            .filter(
                receiver=request.user,
                status=FriendRequest.Status.PENDING,
            )
            .select_related(
                "sender",
                "receiver",
            )
            .order_by("-created_at")
        )

        outgoing = (
            FriendRequest.objects
            .filter(
                sender=request.user,
                status=FriendRequest.Status.PENDING,
            )
            .select_related(
                "sender",
                "receiver",
            )
            .order_by("-created_at")
        )

        return Response(
            {
                "incoming": FriendRequestSerializer(
                    incoming,
                    many=True,
                ).data,
                "outgoing": FriendRequestSerializer(
                    outgoing,
                    many=True,
                ).data,
            }
        )

    def post(self, request):
        username = request.data.get("username", "").strip()

        if not username:
            raise ValidationError(
                {
                    "username":
                    "Username is required."
                }
            )

        receiver = get_object_or_404(
            User,
            username=username,
        )

        friend_request = send_friend_request(
            request.user,
            receiver,
        )

        return Response(
            FriendRequestSerializer(
                friend_request
            ).data,
            status=201,
        )


class FriendRequestAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        friend_request = get_object_or_404(
            FriendRequest,
            pk=pk,
        )

        friend_request = accept_friend_request(
            friend_request,
            request.user,
        )

        return Response(
            FriendRequestSerializer(
                friend_request
            ).data
        )


class FriendRequestRejectView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        friend_request = get_object_or_404(
            FriendRequest,
            pk=pk,
        )

        friend_request = reject_friend_request(
            friend_request,
            request.user,
        )

        return Response(
            FriendRequestSerializer(
                friend_request
            ).data
        )


class FriendListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        users = _with_progress(
            User.objects.filter(
                id__in=friend_ids(request.user)
            )
        ).order_by("username")

        return Response(
            SocialUserSerializer(
                users,
                many=True,
            ).data
        )


class LeaderboardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        scope = request.query_params.get(
            "scope",
            "global",
        ).lower()

        if scope not in {
            "global",
            "friends",
            "group",
        }:
            raise ValidationError(
                {
                    "scope":
                    "Use global, friends or group."
                }
            )

        users = User.objects.filter(
            is_active=True,
            is_staff=False,
        )

        if scope == "group":
            users = users.filter(
                id__in=_group_member_ids(request.user)
                or [request.user.id]
            )

        if scope == "friends":
            allowed_ids = friend_ids(
                request.user
            )

            allowed_ids.append(
                request.user.id
            )

            users = users.filter(
                id__in=allowed_ids
            )

        users = list(
            _with_progress(users).order_by(
                "-total_xp",
                "username",
            )
        )

        data = [
            {
                "rank": index,
                "id": user.id,
                "username": user.username,
                "total_xp": user.total_xp,
                "current_streak": user.current_streak,
                "title": level_info(user.total_xp)["title"],
                # Presence is only shared with friends and group members.
                "is_online": scope != "global" and is_online(user),
            }
            for index, user in enumerate(
                users,
                start=1,
            )
        ]

        return Response(data)

class FriendsActivityView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        group_ids = set(
            _group_member_ids(request.user)
        ) - {request.user.id}

        submissions = (
            Submission.objects
            .filter(
                user_id__in=group_ids | set(
                    friend_ids(request.user)
                ),
                status=Submission.Status.PASSED,
                xp_earned__gt=0,
            )
            .select_related(
                "user",
                "question",
            )
            .order_by(
                "-created_at"
            )[:20]
        )

        data = [
            {
                "username": (
                    submission.user.username
                ),
                "question_id": (
                    submission.question.id
                ),
                "question_title": (
                    submission.question.title
                ),
                "difficulty": (
                    submission.question.difficulty
                ),
                "xp_earned": (
                    submission.xp_earned
                ),
                "solved_at": (
                    submission.created_at
                ),
                "in_group": (
                    submission.user_id in group_ids
                ),
            }
            for submission in submissions
        ]

        return Response(data)

class UserSearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        search = request.query_params.get(
            "search",
            "",
        ).strip()

        if len(search) < 2:
            raise ValidationError(
                {
                    "search":
                    "Enter at least 2 characters."
                }
            )

        users = list(
            _with_progress(
                User.objects
                .filter(
                    username__icontains=search,
                    is_active=True,
                )
                .exclude(
                    id=request.user.id
                )
            )
            .order_by("username")[:20]
        )

        user_ids = [
            user.id
            for user in users
        ]

        relationships = FriendRequest.objects.filter(
            (
                Q(
                    sender=request.user,
                    receiver_id__in=user_ids,
                )
                |
                Q(
                    receiver=request.user,
                    sender_id__in=user_ids,
                )
            )
        ).exclude(
            status=FriendRequest.Status.REJECTED
        )

        relationship_map = {}

        for relationship in relationships:
            other_id = (
                relationship.receiver_id
                if relationship.sender_id == request.user.id
                else relationship.sender_id
            )

            if (
                relationship.status
                == FriendRequest.Status.ACCEPTED
            ):
                relationship_map[other_id] = "FRIENDS"

            elif relationship.sender_id == request.user.id:
                relationship_map[other_id] = "PENDING_OUTGOING"

            else:
                relationship_map[other_id] = "PENDING_INCOMING"

        data = [
            {
                "id": user.id,
                "username": user.username,
                "total_xp": user.total_xp,
                "current_streak": user.current_streak,
                "relationship_status": (
                    relationship_map.get(
                        user.id,
                        "NONE",
                    )
                ),
            }
            for user in users
        ]

        return Response(data)

def _group_member_ids(user):
    group = active_group(user)

    if group is None:
        return []

    return list(
        group.memberships
        .filter(status=GroupMembership.Status.ACTIVE)
        .values_list("user_id", flat=True)
    )


def _serialize_group(group):
    memberships = list(
        group.memberships
        .select_related("user")
        .order_by("created_at")
    )

    stats = {
        user.id: user
        for user in _with_progress(
            User.objects.filter(
                id__in=[m.user_id for m in memberships]
            )
        )
    }

    return {
        "id": group.id,
        "name": group.name,
        "max_members": group.MAX_MEMBERS,
        "members": [
            {
                "id": m.user_id,
                "username": m.user.username,
                "status": m.status,
                "total_xp": stats[m.user_id].total_xp,
                "current_streak": stats[m.user_id].current_streak,
                "is_online": is_online(m.user),
            }
            for m in memberships
        ],
    }


class FriendRemoveView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, user_id):
        remove_friend(request.user, user_id)
        return Response(status=204)


class GroupView(APIView):
    """Your group (or null) plus the group invites waiting on you."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        group = active_group(request.user)

        invites = (
            GroupMembership.objects
            .filter(
                user=request.user,
                status=GroupMembership.Status.INVITED,
            )
            .select_related("group", "invited_by")
            .order_by("-created_at")
        )

        return Response(
            {
                "group": _serialize_group(group) if group else None,
                "invites": [
                    {
                        "id": invite.id,
                        "invited_by": (
                            invite.invited_by.username
                            if invite.invited_by
                            else None
                        ),
                        "group": _serialize_group(invite.group),
                    }
                    for invite in invites
                ],
            }
        )

    def post(self, request):
        group = create_group(
            request.user,
            request.data.get("name", "").strip()[:60],
        )

        return Response(_serialize_group(group), status=201)


class GroupInviteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        invitee = get_object_or_404(
            User,
            username=request.data.get("username", "").strip(),
        )

        invite_to_group(request.user, invitee)

        return Response(
            _serialize_group(active_group(request.user)),
            status=201,
        )


class GroupInviteAcceptView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        group = accept_group_invite(
            get_object_or_404(GroupMembership, pk=pk),
            request.user,
        )

        return Response(_serialize_group(group))


class GroupInviteDeclineView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        decline_group_invite(
            get_object_or_404(GroupMembership, pk=pk),
            request.user,
        )

        return Response(status=204)


class GroupLeaveView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        leave_group(request.user)
        return Response(status=204)

class NotificationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = (
            Notification.objects
            .filter(recipient=request.user)
            .order_by("-created_at")
        )

        return Response(
            NotificationSerializer(
                notifications,
                many=True,
            ).data
        )

class NotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(
            Notification,
            pk=pk,
            recipient=request.user,
        )

        notification.is_read = True

        notification.save(
            update_fields=["is_read"]
        )

        # return Response(status=204)
        return Response(
            {
                "message": "Notification marked as read.",
                "notification_id": notification.id, # type: ignore
                "is_read": notification.is_read,
            }
        )

class NotificationReadAllView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).update(
            is_read=True,
        )

        return Response(status=204)


def _serialize_goal(goal, request_user):
    progress = goal_progress(goal)
    members = goal.group.memberships.filter(
        status=GroupMembership.Status.ACTIVE
    ).select_related("user").order_by("created_at")

    return {
        "id": goal.id,
        "title": goal.title,
        "target_count": goal.target_count,
        "difficulty": goal.difficulty or None,
        "deadline": goal.deadline,
        "status": goal_status(goal),
        "created_by": goal.created_by.username if goal.created_by else None,
        "created_at": goal.created_at,
        "completed_at": goal.completed_at,
        "can_delete": goal.created_by_id == request_user.id,
        "progress": progress["total"],
        "members": [
            {
                "username": m.user.username,
                "solved": progress["members"].get(m.user_id, 0),
            }
            for m in members
        ],
    }


class GroupGoalListCreateView(APIView):
    """Shared goals for your current group (empty list if you have none)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        group = active_group(request.user)
        goals = group.goals.order_by("-created_at") if group else []

        data = [_serialize_goal(goal, request.user) for goal in goals]
        # Active goals first, then completed/expired; newest first within each.
        data.sort(key=lambda goal: goal["status"] != "ACTIVE")

        return Response(data)

    def post(self, request):
        deadline_raw = request.data.get("deadline") or None
        deadline = parse_date(deadline_raw) if deadline_raw else None

        if deadline_raw and deadline is None:
            raise ValidationError({"deadline": "Use the format YYYY-MM-DD."})

        goal = create_group_goal(
            request.user,
            title=str(request.data.get("title", "")),
            target_count=request.data.get("target_count"),
            difficulty=str(request.data.get("difficulty") or ""),
            deadline=deadline,
        )

        return Response(_serialize_goal(goal, request.user), status=201)


class GroupGoalDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        delete_group_goal(request.user, get_object_or_404(GroupGoal, pk=pk))
        return Response(status=204)

