import json

from urllib.error import HTTPError
from urllib.request import urlopen

from django.core.management.base import BaseCommand, CommandError

from questions.models import (
    Question,
    QuestionTopic,
    TestCase,
    Topic,
)
from questions.question_catalog import QUESTION_CATALOG


SOURCE_NAME = "Exercism"
SOURCE_LICENSE = "MIT"

RAW_BASE_URL = (
    "https://raw.githubusercontent.com/"
    "exercism/problem-specifications/main/exercises"
)

SOURCE_BASE_URL = (
    "https://github.com/"
    "exercism/problem-specifications/tree/main/exercises"
)


class Command(BaseCommand):
    help = "Import coding questions into CodeGrind"

    def handle(self, *args, **options):
        self.stdout.write("Starting question import...")

        for question_data in QUESTION_CATALOG:
            self.import_question(question_data)

        self.stdout.write(
            self.style.SUCCESS(
                "Question import complete."
            )
        )

    def fetch_description(self, slug):
        possible_files = [
            "instructions.md",
            "description.md",
        ]

        for filename in possible_files:
            description_url = (
                f"{RAW_BASE_URL}/{slug}/{filename}"
            )

            try:
                with urlopen(description_url) as response:
                    return response.read().decode("utf-8")

            except HTTPError as error:
                if error.code == 404:
                    continue

                raise

        raise CommandError(
            f"No description found for Exercism exercise: {slug}"
        )

    def fetch_canonical_data(self, slug):
        canonical_url = (
            f"{RAW_BASE_URL}/{slug}/canonical-data.json"
        )

        try:
            with urlopen(canonical_url) as response:
                return json.loads(
                    response.read().decode("utf-8")
                )

        except HTTPError as error:
            if error.code == 404:
                raise CommandError(
                    f"No canonical test data found for: {slug}"
                )

            raise

    def flatten_cases(self, cases):
        flattened = []

        for case in cases:
            if "cases" in case:
                flattened.extend(
                    self.flatten_cases(case["cases"])
                )

            elif "uuid" in case:
                flattened.append(case)

        return flattened

    def import_test_cases(self, question, slug):
        canonical_data = self.fetch_canonical_data(
            slug
        )

        cases = self.flatten_cases(
            canonical_data.get("cases", [])
        )

        superseded_uuids = {
            case["reimplements"]
            for case in cases
            if case.get("reimplements")
        }

        active_cases = [
            case
            for case in cases
            if case["uuid"] not in superseded_uuids
        ]

        for order, case in enumerate(
            active_cases,
            start=1,
        ):
            TestCase.objects.update_or_create(
                source_uuid=case["uuid"],
                defaults={
                    "question": question,
                    "description": case.get(
                        "description",
                        "",
                    ),
                    "property_name": case.get(
                        "property",
                        "",
                    ),
                    "input_data": case.get(
                        "input",
                        {},
                    ),
                    "expected_output": case.get(
                        "expected",
                    ),
                    "order": order,
                    # First case is the public sample shown in the editor;
                    # the rest are hidden and only used for grading.
                    "is_hidden": order != 1,
                },
            )

        self.stdout.write(
            f"  Imported {len(active_cases)} tests"
        )

    def import_question(self, question_data):
        slug = question_data["source_slug"]

        description = self.fetch_description(slug)

        topics = []

        for topic_name in question_data["topics"]:
            try:
                topic = Topic.objects.get(
                    name=topic_name,
                )

            except Topic.DoesNotExist:
                raise CommandError(
                    f"Unknown CodeGrind topic: {topic_name}"
                )

            topics.append(topic)

        question, created = Question.objects.update_or_create(
            source_name=SOURCE_NAME,
            source_slug=slug,
            defaults={
                "title": question_data["title"],
                "description": description,
                "difficulty": question_data["difficulty"],
                "source_url": f"{SOURCE_BASE_URL}/{slug}",
                "source_license": SOURCE_LICENSE,
            },
        )

        QuestionTopic.objects.filter(
            question=question,
        ).delete()

        for topic in topics:
            QuestionTopic.objects.create(
                question=question,
                topic=topic,
            )

        self.import_test_cases(
            question=question,
            slug=slug,
        )

        action = "Created" if created else "Updated"

        self.stdout.write(
            f"{action}: {question.title}"
        )