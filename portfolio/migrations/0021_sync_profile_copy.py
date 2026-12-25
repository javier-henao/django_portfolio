from django.db import migrations

PROFILE_COPY = {
    "role": "Ingeniero de Software | Docente de tecnología y robótica",
    "role_en": "Software Engineer | Technology and Robotics Teacher",
    "availability": "Abierto a oportunidades en desarrollo de software y docencia.",
    "availability_en": "Open to opportunities in software development and teaching.",
    "hero_sentence": (
        "Soy ingeniero de software y docente de tecnología. Desarrollo con "
        "Python y enseño programación, datos e IA con proyectos reales."
    ),
    "hero_sentence_en": (
        "I'm a software engineer and technology teacher. I build with Python "
        "and teach programming, data and AI through real projects."
    ),
    "bio": (
        "Desarrollo software con Python y enseño tecnología. Soy Ingeniero de "
        "Software y Especialista en Ciberseguridad, y estoy terminando la "
        "Especialización en Inteligencia Artificial (grado previsto en marzo de "
        "2027). Me formé en docencia universitaria con un Diplomado de la "
        "Universidad Nacional de Colombia y un curso de ambientes virtuales de "
        "aprendizaje de la UNAD.\n\n"
        "Vengo de 19 años en la industria, en Smurfit Westrock, donde lideré "
        "equipos, documenté procesos y los automaticé con Python y Streamlit. "
        "Hoy llevo esa experiencia al aula: diseño clases virtuales y "
        "presenciales con proyectos reales, laboratorios remotos y evaluación "
        "formativa."
    ),
    "bio_en": (
        "I build software with Python and teach technology. I'm a Software "
        "Engineer and Cybersecurity Specialist, currently completing a "
        "Specialization in Artificial Intelligence (expected graduation in "
        "March 2027). I trained in university teaching through a Diploma from "
        "Universidad Nacional de Colombia and a virtual learning environments "
        "course from UNAD.\n\n"
        "I come from 19 years in industry at Smurfit Westrock, where I led "
        "teams, documented processes and automated them with Python and "
        "Streamlit. Today I bring that experience to the classroom: I design "
        "virtual and face-to-face classes with real projects, remote labs and "
        "formative assessment."
    ),
    "meta_description": (
        "Portafolio de Javier Henao: ingeniero de software y docente de "
        "tecnología. Proyectos, docencia, trayectoria y clases gratuitas."
    ),
    "meta_description_en": (
        "Portfolio of Javier Henao: software engineer and technology teacher. "
        "Projects, teaching, career and free classes."
    ),
    "sheet_role": "Ingeniero de Software | Docente de tecnología y robótica",
    "sheet_role_en": "Software Engineer | Technology and Robotics Teacher",
    "sheet_teaching": (
        "Diplomado en Docencia Universitaria (UNAL) y curso de ambientes "
        "virtuales de aprendizaje (UNAD)"
    ),
    "sheet_teaching_en": (
        "Diploma in University Teaching (UNAL) and virtual learning "
        "environments course (UNAD)"
    ),
}


def sync_profile_copy(apps, schema_editor):
    Profile = apps.get_model("portfolio", "Profile")
    Profile.objects.update(**PROFILE_COPY)


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0020_profile_availability_profile_availability_en_and_more"),
    ]

    operations = [
        migrations.RunPython(sync_profile_copy, migrations.RunPython.noop),
    ]
