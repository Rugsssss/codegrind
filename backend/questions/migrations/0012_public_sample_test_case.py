from django.db import migrations


def publish_first_test_case(apps, schema_editor):
    """Every question previously had all cases hidden, and the editor fell
    back to showing the first hidden one. Make that first case an explicit
    public sample so hidden cases are never exposed."""
    Question = apps.get_model("questions", "Question")

    for question in Question.objects.all():
        cases = question.test_cases.order_by("order")
        if cases.exists() and not cases.filter(is_hidden=False).exists():
            first = cases.first()
            first.is_hidden = False
            first.save(update_fields=["is_hidden"])


class Migration(migrations.Migration):
    dependencies = [
        ("questions", "0011_submission_xp_earned"),
    ]

    operations = [
        migrations.RunPython(publish_first_test_case, migrations.RunPython.noop),
    ]
