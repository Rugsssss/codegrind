from django.db import migrations


def remove_canva(apps, schema_editor):
    Company = apps.get_model("questions", "Company")

    Company.objects.filter(
        name="Canva",
    ).delete()


def restore_canva(apps, schema_editor):
    Company = apps.get_model("questions", "Company")

    Company.objects.get_or_create(
        name="Canva",
    )


class Migration(migrations.Migration):

    dependencies = [
        ("questions", "0006_companytopicscore_source_name_and_more"),
    ]

    operations = [
        migrations.RunPython(
            remove_canva,
            restore_canva,
        ),
    ]