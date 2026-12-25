from django.db import migrations

TOPICS = [
    {
        "slug": "programacion",
        "order": 1,
        "name": "Programación",
        "name_en": "Programming",
        "description": "Python, Django, FastAPI y fundamentos de desarrollo web.",
        "description_en": "Python, Django, FastAPI and web development fundamentals.",
    },
    {
        "slug": "datos-e-ia",
        "order": 2,
        "name": "Datos e IA",
        "name_en": "Data and AI",
        "description": "Análisis de datos, machine learning y procesamiento de lenguaje natural.",
        "description_en": "Data analysis, machine learning and natural language processing.",
    },
    {
        "slug": "ciberseguridad-y-cloud",
        "order": 3,
        "name": "Ciberseguridad y cloud",
        "name_en": "Cybersecurity and cloud",
        "description": "Fundamentos de seguridad, buenas prácticas y despliegue en la nube.",
        "description_en": "Security fundamentals, good practices and cloud deployment.",
    },
    {
        "slug": "robotica-educativa",
        "order": 4,
        "name": "Robótica educativa",
        "name_en": "Educational robotics",
        "description": "Arduino, sensores y proyectos para aprender haciendo.",
        "description_en": "Arduino, sensors and hands-on projects.",
    },
    {
        "slug": "docencia-y-aprendizaje",
        "order": 5,
        "name": "Docencia y aprendizaje",
        "name_en": "Teaching and learning",
        "description": "Diseño de clases, evaluación y aulas virtuales.",
        "description_en": "Class design, assessment and virtual classrooms.",
    },
]


def seed(apps, schema_editor):
    TrainingTopic = apps.get_model("portfolio", "TrainingTopic")
    for topic in TOPICS:
        TrainingTopic.objects.get_or_create(
            slug=topic["slug"],
            defaults={
                "order": topic["order"],
                "name": topic["name"],
                "name_en": topic["name_en"],
                "description": topic["description"],
                "description_en": topic["description_en"],
            },
        )


def unseed(apps, schema_editor):
    TrainingTopic = apps.get_model("portfolio", "TrainingTopic")
    for topic in TOPICS:
        TrainingTopic.objects.filter(
            slug=topic["slug"], videos__isnull=True
        ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0014_trainingtopic_profile_show_training_and_more"),
    ]

    operations = [migrations.RunPython(seed, unseed)]
