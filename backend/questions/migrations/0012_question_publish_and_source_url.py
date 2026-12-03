from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("questions", "0011_submission_xp_earned"),
    ]

    operations = [
        migrations.AddField(
            model_name="question",
            name="is_published",
            field=models.BooleanField(default=True),
        ),
        migrations.AlterField(
            model_name="question",
            name="source_url",
            field=models.URLField(blank=True),
        ),
    ]
