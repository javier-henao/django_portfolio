from django.db import migrations

OLD = (
    "A continuación encontraras listados todos los proyectos que he realizado "
    "y los que están en desarrollo:"
)
NEW = (
    "A continuación encontrarás todos los proyectos que he realizado y los "
    "que están en desarrollo:"
)


def forwards(apps, schema_editor):
    Profile = apps.get_model("portfolio", "Profile")
    Profile.objects.filter(project_intro=OLD).update(project_intro=NEW)


def backwards(apps, schema_editor):
    Profile = apps.get_model("portfolio", "Profile")
    Profile.objects.filter(project_intro=NEW).update(project_intro=OLD)


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0009_translate_seed_projects"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
