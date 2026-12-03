from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError

from moderation.permissions import MODERATOR_GROUP


class Command(BaseCommand):
    help = "Grant Content Moderator role to an existing CodeGrind account."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(username=options["username"]).first()
        if user is None:
            raise CommandError("No user with that username exists. Register first.")
        group, _ = Group.objects.get_or_create(name=MODERATOR_GROUP)
        user.groups.add(group)
        self.stdout.write(self.style.SUCCESS(f"Moderator role assigned to {user.username}."))
