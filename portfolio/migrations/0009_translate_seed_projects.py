from django.db import migrations

TRANSLATIONS = {
    "Portafolio Personal": (
        "Personal Portfolio",
        "Personal portfolio built with Django.",
    ),
    "Proyecto Web App": (
        "Web App Project",
        "Order and store management (under construction).",
    ),
    "Gestion de Citas CASIN": (
        "CASIN Appointment Management",
        "Appointment management project for the CASIN foundation.",
    ),
    "Gestión de Citas CASIN": (
        "CASIN Appointment Management",
        "Appointment management project for the CASIN foundation.",
    ),
    "CASIN — Sistema de gestión de citas": (
        "CASIN Appointment Management",
        "Platform built with Django + PostgreSQL to schedule appointments, "
        "manage clinical records and send WhatsApp and email notifications.",
    ),
}


def forwards(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    for title, (title_en, description_en) in TRANSLATIONS.items():
        Project.objects.filter(title=title, title_en="").update(
            title_en=title_en, description_en=description_en
        )


def backwards(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    Project.objects.filter(
        title_en__in=[v[0] for v in TRANSLATIONS.values()]
    ).update(title_en="", description_en="")


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0008_contactmessage_profile_bio_en_profile_cv_en_and_more"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
