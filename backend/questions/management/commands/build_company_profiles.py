import csv
import io
from collections import defaultdict
from decimal import Decimal
from urllib.parse import quote
from urllib.request import urlopen

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from questions.company_topic_mapping import TOPIC_MAPPING
from questions.models import Company, CompanyTopicScore, Topic


COMPANIES = [
    "Accenture",
    "TikTok",
    "Google",
    "Amazon",
    "Goldman Sachs",
    "Apple",
    "Meta",
    "Microsoft",
    "Atlassian",
]

SOURCE_NAME = "liquidslr/leetcode-company-wise-problems"
SOURCE_WINDOW = "six_months"

RAW_BASE_URL = (
    "https://raw.githubusercontent.com/"
    "liquidslr/leetcode-company-wise-problems/"
    "main"
)

SOURCE_BASE_URL = (
    "https://github.com/"
    "liquidslr/leetcode-company-wise-problems/"
    "blob/main"
)


class Command(BaseCommand):
    help = "Build company topic profiles for CodeGrind"

    def add_arguments(self, parser):
        parser.add_argument(
            "--company",
            type=str,
            help="Build a profile for one company only.",
        )

    def handle(self, *args, **options):
        requested_company = options.get("company")

        if requested_company:
            if requested_company not in COMPANIES:
                raise CommandError(
                    f"Unsupported company: {requested_company}"
                )

            companies = [requested_company]
        else:
            companies = COMPANIES

        for company_name in companies:
            self.build_profile(company_name)

        self.stdout.write(
            self.style.SUCCESS(
                "Company profile build complete."
            )
        )

    def build_profile(self, company_name):
        self.stdout.write(
            f"\nBuilding topic profile for {company_name}..."
        )

        rows = self.fetch_rows(company_name)

        topic_totals = self.calculate_topic_totals(
            rows
        )

        scores = self.normalize_scores(
            topic_totals
        )

        self.save_scores(
            company_name,
            scores,
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"{company_name} profile complete."
            )
        )

    def fetch_rows(self, company_name):
        encoded_company = quote(company_name)

        raw_url = (
            f"{RAW_BASE_URL}/"
            f"{encoded_company}/"
            "3.%20Six%20Months.csv"
        )

        try:
            with urlopen(raw_url) as response:
                csv_text = response.read().decode(
                    "utf-8-sig"
                )

        except Exception as error:
            raise CommandError(
                f"Could not fetch data for "
                f"{company_name}: {error}"
            )

        reader = csv.DictReader(
            io.StringIO(csv_text)
        )

        return list(reader)

    def calculate_topic_totals(self, rows):
        totals = defaultdict(float)

        for row in rows:
            frequency_text = row.get(
                "Frequency",
                "",
            )

            topics_text = row.get(
                "Topics",
                "",
            )

            if not frequency_text or not topics_text:
                continue

            frequency = float(
                frequency_text
            )

            raw_topics = [
                topic.strip()
                for topic in topics_text.split(",")
            ]

            canonical_topics = set()

            for raw_topic in raw_topics:
                canonical_topic = TOPIC_MAPPING.get(
                    raw_topic
                )

                if canonical_topic:
                    canonical_topics.add(
                        canonical_topic
                    )

            for topic_name in canonical_topics:
                totals[topic_name] += frequency

        return totals

    def normalize_scores(self, totals):
        if not totals:
            raise CommandError(
                "No mapped topics were found."
            )

        highest_total = max(
            totals.values()
        )

        scores = {}

        for topic_name, total in totals.items():
            normalized = (
                total / highest_total
            ) * 10

            scores[topic_name] = Decimal(
                str(round(normalized, 2))
            )

        return scores

    @transaction.atomic
    def save_scores(
        self,
        company_name,
        scores,
    ):
        try:
            company = Company.objects.get(
                name=company_name
            )

        except Company.DoesNotExist:
            raise CommandError(
                f"Company not found: {company_name}"
            )

        encoded_company = quote(
            company_name
        )

        source_url = (
            f"{SOURCE_BASE_URL}/"
            f"{encoded_company}/"
            "3.%20Six%20Months.csv"
        )

        topics = {
            topic.name: topic
            for topic in Topic.objects.all()
        }

        CompanyTopicScore.objects.filter(
            company=company
        ).delete()

        for topic_name, score in scores.items():
            topic = topics.get(
                topic_name
            )

            if not topic:
                raise CommandError(
                    f"Topic not found: {topic_name}"
                )

            CompanyTopicScore.objects.create(
                company=company,
                topic=topic,
                score=score,
                source_name=SOURCE_NAME,
                source_url=source_url,
                source_window=SOURCE_WINDOW,
            )

            self.stdout.write(
                f"  {topic_name}: {score}"
            )