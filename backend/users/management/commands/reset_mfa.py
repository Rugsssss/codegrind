from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice


class Command(BaseCommand):
    help = (
        "Recovery for a user who lost their authenticator app: removes "
        "their MFA devices. Verify the user's "
        "identity before running this."
    )

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        user = get_user_model().objects.filter(
            username=options["username"]
        ).first()

        if user is None:
            raise CommandError(f"No user named {options['username']!r}.")

        deleted, _ = TOTPDevice.objects.filter(user=user).delete()

        self.stdout.write(
            self.style.SUCCESS(
                f"Removed {deleted} MFA device(s) for {user.username}. "
                "They can log in with just their password and set up MFA again."
            )
        )
