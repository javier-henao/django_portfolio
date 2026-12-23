from django.db import migrations

EXPERIENCE = [
    {
        "order": 1,
        "role": "Segundo operario, Planta de Tratamiento de Madera",
        "role_en": "Second Operator, Wood Treatment Plant",
        "company": "Smurfit Westrock Colombia",
        "period": "Jun 2017 - Actual",
        "period_en": "Jun 2017 - Present",
        "description": (
            "Optimización de procesos productivos y control operativo.\n"
            "Liderazgo de equipos de trabajo por turnos.\n"
            "Registro y análisis de datos operativos para mejora continua."
        ),
        "description_en": (
            "Optimization of production processes and operational control.\n"
            "Shift team leadership.\n"
            "Recording and analysis of operational data for continuous improvement."
        ),
    },
    {
        "order": 2,
        "role": (
            "Ayudante de almacén / Ayudante general de planta / "
            "Incremento de producción"
        ),
        "role_en": (
            "Warehouse Assistant / General Plant Assistant / "
            "Production Increase"
        ),
        "company": "Smurfit Kappa Colombia",
        "period": "Mar 2007 - Jun 2017",
        "period_en": "Mar 2007 - Jun 2017",
        "description": "",
        "description_en": "",
    },
]

CERTIFICATIONS = [
    {"order": 1, "name": "Junior Cybersecurity Analyst", "issuer": "Cisco", "year": ""},
    {"order": 2, "name": "Ethical Hacker", "issuer": "Cisco", "year": ""},
    {"order": 3, "name": "Scrum SFPC™", "issuer": "CertiProf", "year": "2025"},
    {"order": 4, "name": "Data Analytics", "issuer": "CertJoin", "year": ""},
    {"order": 5, "name": "Django, Python, SQL", "issuer": "DevTalles", "year": ""},
]

PROJECT_IMAGES = [
    (
        ["Portafolio Personal", "Personal Portfolio"],
        ["portfolio/images/Proyecto_en_construccion_57teEbW.jpg", ""],
        "portfolio/images/portafolio.jpg",
    ),
    (
        ["Proyecto Web App", "Web App Project"],
        ["portfolio/images/Proyecto_en_construccion_X8shDL1.jpg", ""],
        "portfolio/images/proyecto-web-app.jpg",
    ),
]


def forwards(apps, schema_editor):
    Experience = apps.get_model("portfolio", "Experience")
    Certification = apps.get_model("portfolio", "Certification")
    Project = apps.get_model("portfolio", "Project")

    if not Experience.objects.exists():
        for item in EXPERIENCE:
            Experience.objects.create(**item)

    if not Certification.objects.exists():
        for item in CERTIFICATIONS:
            Certification.objects.create(**item)

    for titles, old_images, new_image in PROJECT_IMAGES:
        Project.objects.filter(title__in=titles, image__in=old_images).update(
            image=new_image
        )


def backwards(apps, schema_editor):
    Experience = apps.get_model("portfolio", "Experience")
    Certification = apps.get_model("portfolio", "Certification")
    Experience.objects.all().delete()
    Certification.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0012_certification_experience_profile_github_url_and_more"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
