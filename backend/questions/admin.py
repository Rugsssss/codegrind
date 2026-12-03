from django.contrib import admin

from .models import (
    Company,
    CompanyTopicScore,
    Question,
    QuestionTopic,
    Topic,
)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
    )

    search_fields = (
        "name",
    )


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
    )

    search_fields = (
        "name",
    )


@admin.register(CompanyTopicScore)
class CompanyTopicScoreAdmin(admin.ModelAdmin):
    list_display = (
        "company",
        "topic",
        "score",
    )

    list_filter = (
        "company",
        "topic",
    )


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "difficulty",
        "source_name",
    )

    list_filter = (
        "difficulty",
        "source_name",
    )

    search_fields = (
        "title",
    )


@admin.register(QuestionTopic)
class QuestionTopicAdmin(admin.ModelAdmin):
    list_display = (
        "question",
        "topic",
    )

    list_filter = (
        "topic",
    )