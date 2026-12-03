from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    email = models.EmailField(unique=True)

    target_company = models.CharField(
        max_length=100,
        blank=True,
    )

    experience_level = models.CharField(
        max_length=50,
        blank=True,
    )

    preferred_language = models.CharField(
        max_length=50,
        blank=True,
    )

    # Presence for friends' online dots (see users/presence.py).
    last_seen = models.DateTimeField(
        null=True,
        blank=True,
    )

    # Privacy: lets a user appear offline to friends.
    show_online = models.BooleanField(
        default=True,
    )

    def __str__(self):
        return self.username