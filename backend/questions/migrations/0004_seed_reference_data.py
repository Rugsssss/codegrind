from django.db import migrations


COMPANIES = [
    "Accenture",
    "TikTok",
    "Google",
    "Amazon",
    "Goldman Sachs",
    "Canva",
    "Apple",
    "Meta",
    "Microsoft",
    "Atlassian",
]


TOPICS = [
    "Arrays",
    "Strings",
    "Hash Tables",
    "Linked Lists",
    "Stacks & Queues",
    "Trees",
    "Heaps / Priority Queues",
    "Graphs",
    "Searching",
    "Sorting",
    "Two Pointers / Sliding Window",
    "Recursion & Backtracking",
    "Dynamic Programming",
    "Greedy Algorithms",
    "Bit Manipulation & Math",
]


def seed_reference_data(apps, schema_editor):
    Company = apps.get_model("questions", "Company")
    Topic = apps.get_model("questions", "Topic")

    for company_name in COMPANIES:
        Company.objects.get_or_create(
            name=company_name,
        )

    for topic_name in TOPICS:
        Topic.objects.get_or_create(
            name=topic_name,
        )


def remove_reference_data(apps, schema_editor):
    Company = apps.get_model("questions", "Company")
    Topic = apps.get_model("questions", "Topic")

    Company.objects.filter(
        name__in=COMPANIES,
    ).delete()

    Topic.objects.filter(
        name__in=TOPICS,
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("questions", "0003_question_questiontopic"),
    ]

    operations = [
        migrations.RunPython(
            seed_reference_data,
            remove_reference_data,
        ),
    ]