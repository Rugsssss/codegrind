from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "CodeGrind Profile",
            {
                "fields": (
                    "target_company",
                    "experience_level",
                    "preferred_language",
                )
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "CodeGrind Profile",
            {
                "fields": (
                    "email",
                    "target_company",
                    "experience_level",
                    "preferred_language",
                )
            },
        ),
    )