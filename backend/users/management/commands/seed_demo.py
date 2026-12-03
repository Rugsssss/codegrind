from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from progress.models import UserProgress
from questions.models import Company
from social.models import FriendRequest, StudyGroup
from social.services import (
    accept_group_invite,
    create_group,
    create_group_goal,
    invite_to_group,
    send_friend_request,
)


DEMO_PASSWORD = "Demo!Grind2026"

# username, total XP, current streak
DEMO_USERS = [
    ("demo_alex", 420, 4),
    ("demo_sam", 610, 9),
    ("demo_priya", 150, 1),
    ("demo_jordan", 880, 12),
]


class Command(BaseCommand):
    help = (
        "Create demo accounts with XP, streaks, friends, a pending friend "
        "request, a study group with a shared goal and notifications, "
        "for local demos. "
        f"All demo users share the password {DEMO_PASSWORD!r}."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete the existing demo_* users first and recreate them.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        usernames = [username for username, _, _ in DEMO_USERS]

        if options["reset"]:
            # Groups outlive their creator (SET_NULL), so remove them explicitly.
            StudyGroup.objects.filter(created_by__username__in=usernames).delete()
            User.objects.filter(username__in=usernames).delete()
        elif User.objects.filter(username__in=usernames).exists():
            self.stdout.write(
                "Demo users already exist. Use --reset to recreate them."
            )
            return

        company = Company.objects.order_by("name").first()
        today = timezone.localdate()
        users = {}

        for username, xp, streak in DEMO_USERS:
            user = User.objects.create_user(
                username=username,
                email=f"{username}@codegrind.local",
                password=DEMO_PASSWORD,
                target_company=company.name if company else "",
                experience_level="STUDENT",
                preferred_language="python",
            )
            UserProgress.objects.create(
                user=user,
                total_xp=xp,
                current_streak=streak,
                longest_streak=streak,
                last_solved_date=today - timedelta(days=0 if streak else 2),
            )
            users[username] = user

        alex, sam, priya, jordan = (users[name] for name in usernames)

        # Friendships (accepted), going through the real services so the
        # matching notifications are created too.
        for other in (sam, jordan):
            FriendRequest.objects.create(
                sender=alex,
                receiver=other,
                status=FriendRequest.Status.ACCEPTED,
                responded_at=timezone.now(),
            )

        # A pending request for demo_alex to accept or reject during the demo.
        send_friend_request(priya, alex)

        # Study group: alex creates it, sam joins, jordan has a pending invite.
        create_group(alex, "Demo Prep Room")
        accept_group_invite(invite_to_group(alex, sam), sam)
        invite_to_group(alex, jordan)
        create_group_goal(
            alex,
            "Prep week sprint",
            5,
            deadline=today + timedelta(days=7),
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(users)} demo users ({', '.join(usernames)}), "
                f"password {DEMO_PASSWORD!r}. Log in as demo_alex for the "
                "full social demo."
            )
        )
