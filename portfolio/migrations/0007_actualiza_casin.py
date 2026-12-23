from django.db import migrations

OLD_TITLE = "Gestion de Citas CASIN"
NEW_TITLE = "CASIN — Sistema de gestión de citas"
OLD_DESCRIPTION = "Sistema de gestión de citas para el sector salud."
NEW_DESCRIPTION = (
    "Plataforma Django + PostgreSQL para agendar citas, gestionar historia clínica "
    "y avisos por WhatsApp y correo."
)


def forwards(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    Project.objects.filter(title__in=[OLD_TITLE, NEW_TITLE]).update(
        title=NEW_TITLE,
        description=NEW_DESCRIPTION,
        image="portfolio/images/casin-menu.jpg",
        url="https://casin.javierhenao.com",
    )


def backwards(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    Project.objects.filter(title=NEW_TITLE).update(
        title=OLD_TITLE,
        description=OLD_DESCRIPTION,
        image="portfolio/images/Proyecto_en_construccion.jpg",
        url="",
    )


class Migration(migrations.Migration):

    dependencies = [
        ("portfolio", "0006_profile_contact_email_profile_whatsapp"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
