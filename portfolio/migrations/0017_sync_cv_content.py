from django.core.files.storage import default_storage
from django.db import migrations

PROFILE_FIELDS = {
    "role": "Ingeniero de Software | Docente Universitario",
    "role_en": "Software Engineer | University Lecturer",
    "location": "El Cerrito, Valle del Cauca",
    "hero_sentence": (
        "Ingeniero de software y docente universitario. Docencia virtual, "
        "ciberseguridad e inteligencia artificial."
    ),
    "hero_sentence_en": (
        "Software engineer and university lecturer. Virtual teaching, "
        "cybersecurity and artificial intelligence."
    ),
    "bio": (
        "Ingeniero de Software con formación para la docencia universitaria "
        "virtual en áreas STEM, Especialista en Ciberseguridad y con la "
        "Especialización en Inteligencia Artificial en curso (grado previsto en "
        "marzo de 2027), con Diplomado en Docencia Universitaria (Universidad "
        "Nacional de Colombia) y curso de ambientes virtuales de aprendizaje "
        "(UNAD). 19 años de experiencia industrial, liderazgo de equipos y "
        "transformación digital. Diseño clases virtuales aplicadas, sincrónicas "
        "y asincrónicas, con laboratorios remotos y proyectos reales, en "
        "programación con Python, Django, bases de datos, analítica, "
        "ciberseguridad e inteligencia artificial."
    ),
    "bio_en": (
        "Software Engineer with training for virtual university teaching in "
        "STEM areas, Cybersecurity Specialist, and currently completing a "
        "Specialization in Artificial Intelligence (expected graduation in "
        "March 2027), with a Diploma in University Teaching (Universidad "
        "Nacional de Colombia) and a course in virtual learning environments "
        "(UNAD). 19 years of industrial experience, team leadership and digital "
        "transformation. I design applied virtual classes, synchronous and "
        "asynchronous, with remote labs and real projects, in programming with "
        "Python, Django, databases, analytics, cybersecurity and artificial "
        "intelligence."
    ),
    "meta_description": (
        "Portafolio de Javier Henao: ingeniero de software y docente "
        "universitario. Proyectos, docencia, trayectoria y clases gratuitas."
    ),
    "meta_description_en": (
        "Portfolio of Javier Henao: software engineer and university lecturer. "
        "Projects, teaching, career and free classes."
    ),
    "project_intro": (
        "Proyectos de software, datos e inteligencia artificial, ciberseguridad, "
        "cloud y automatización. Cada uno con su contexto, tecnologías y "
        "resultados."
    ),
    "project_intro_en": (
        "Software, data and artificial intelligence, cybersecurity, cloud and "
        "automation projects. Each one with its context, technologies and "
        "results."
    ),
    "sheet_role": "Ingeniero de Software | Docente Universitario",
    "sheet_role_en": "Software Engineer | University Lecturer",
    "sheet_education": "Ingeniería de Software",
    "sheet_education_en": "Software Engineering",
    "sheet_specialty": "Ciberseguridad",
    "sheet_specialty_en": "Cybersecurity",
    "sheet_learning": "Inteligencia Artificial (en curso)",
    "sheet_learning_en": "Artificial Intelligence (in progress)",
    "sheet_focus": "Backend, datos, seguridad y docencia",
    "sheet_focus_en": "Backend, data, security and teaching",
    "skills": (
        "Python, Django, FastAPI, SQL, PostgreSQL, Power BI, Machine Learning, "
        "Ciberseguridad, Docencia virtual"
    ),
    "languages": "Español (nativo) · Inglés B1 (lectura técnica)",
    "languages_en": "Spanish (native) · English B1 (technical reading)",
    "linkedin_url": "https://www.linkedin.com/in/javier-henao",
}

EXPERIENCE = [
    {
        "kind": "teaching",
        "order": 1,
        "role": "Docente de robótica",
        "role_en": "Robotics Teacher",
        "company": "Clases particulares y Colegio Providencia",
        "period": "2025",
        "period_en": "2025",
        "description": (
            "Dicté clases de robótica educativa a estudiantes particulares y a "
            "niños de grado 6.º del Colegio Providencia.\n"
            "Orienté el diseño, la construcción y la implementación de un brazo "
            "robótico como proyecto integrador, articulando mecánica, electrónica "
            "y programación."
        ),
        "description_en": (
            "Taught educational robotics to private students and sixth-grade "
            "children at Colegio Providencia.\n"
            "Guided the design, construction and implementation of a robotic arm "
            "as an integrative project, combining mechanics, electronics and "
            "programming."
        ),
    },
    {
        "kind": "work",
        "order": 1,
        "role": "Segundo Operario, Planta de Tratamiento de Madera",
        "role_en": "Second Operator, Wood Treatment Plant",
        "company": "Smurfit Westrock (antes Smurfit Kappa) · Yumbo, Valle del Cauca",
        "period": "jun 2017 - actualidad",
        "period_en": "Jun 2017 - Present",
        "description": (
            "Implementación del sistema de gestión forestal INFLOR y capacitación "
            "de usuarios para su adopción.\n"
            "Elaboración del manual de uso del sistema para reforzar las "
            "capacitaciones y el soporte.\n"
            "Liderazgo de equipos por turnos, inducción y transferencia de "
            "conocimiento operativo.\n"
            "Digitalización de procesos con Python, Streamlit y SQLite: checklist, "
            "monitoreo de temperatura de motores y control de acceso por roles.\n"
            "Automatización e IoT: propuesta de detección de atascos con Arduino "
            "y sensores IR; rediseño y mejora de equipos."
        ),
        "description_en": (
            "Implemented the INFLOR forest management system and trained users "
            "for its adoption.\n"
            "Wrote the system user manual to support training and help desk "
            "tasks.\n"
            "Led shift teams, onboarding and operational knowledge transfer.\n"
            "Digitized processes with Python, Streamlit and SQLite: checklist, "
            "motor temperature monitoring and role-based access control.\n"
            "Automation and IoT: designed an Arduino and IR sensor jam detection "
            "proposal; redesigned and improved equipment."
        ),
    },
    {
        "kind": "work",
        "order": 2,
        "role": "Ayudante de Almacén",
        "role_en": "Warehouse Assistant",
        "company": "Smurfit Westrock (antes Smurfit Kappa) · Yumbo, Valle del Cauca",
        "period": "2009 - 2017",
        "period_en": "2009 - 2017",
        "description": (
            "Inventarios, recepción y despacho de materiales; soporte a producción."
        ),
        "description_en": (
            "Inventory, receiving and dispatching of materials; production support."
        ),
    },
    {
        "kind": "work",
        "order": 3,
        "role": "Ayudante General de Planta",
        "role_en": "General Plant Assistant",
        "company": "Smurfit Westrock (antes Smurfit Kappa) · Yumbo, Valle del Cauca",
        "period": "2007 - 2009",
        "period_en": "2007 - 2009",
        "description": "Apoyo operativo y aumento de capacidad.",
        "description_en": "Operational support and capacity increase.",
    },
]

CERTIFICATIONS = [
    {
        "order": 1,
        "name": "Ethical Hacker",
        "name_en": "Ethical Hacker",
        "issuer": "Cisco",
        "year": "2025",
    },
    {
        "order": 2,
        "name": "Junior Cybersecurity Analyst Career Path",
        "name_en": "Junior Cybersecurity Analyst Career Path",
        "issuer": "Cisco",
        "year": "2025",
    },
    {
        "order": 3,
        "name": "Introduction to Cybersecurity",
        "name_en": "Introduction to Cybersecurity",
        "issuer": "Cisco",
        "year": "2025",
    },
    {
        "order": 4,
        "name": "Inteligencia Artificial y Pensamiento Crítico",
        "name_en": "Artificial Intelligence and Critical Thinking",
        "issuer": "Planeta Formación y Universidades",
        "year": "2024",
    },
    {
        "order": 5,
        "name": "Data Analytics Certified Associate",
        "name_en": "Data Analytics Certified Associate",
        "issuer": "CertJoin",
        "year": "2025",
    },
    {
        "order": 6,
        "name": "Seminario Inteligencia de Negocios con Power BI",
        "name_en": "Business Intelligence with Power BI Seminar",
        "issuer": "BIT",
        "year": "2025",
    },
]

EDUCATION = [
    {
        "kind": "academic",
        "order": 1,
        "title": "Especialización en Inteligencia Artificial",
        "title_en": "Specialization in Artificial Intelligence",
        "institution": "Universidad Autónoma de Occidente",
        "period": "ene 2026 - mar 2027",
        "period_en": "Jan 2026 - Mar 2027",
        "note": "En curso; grado previsto en marzo de 2027",
        "note_en": "In progress; expected graduation in March 2027",
    },
    {
        "kind": "academic",
        "order": 2,
        "title": "Especialista en Ciberseguridad",
        "title_en": "Specialist in Cybersecurity",
        "institution": "Corporación Universitaria Iberoamericana",
        "period": "ene 2025 - mar 2026",
        "period_en": "Jan 2025 - Mar 2026",
        "note": "",
        "note_en": "",
    },
    {
        "kind": "academic",
        "order": 3,
        "title": "Ingeniería de Software",
        "title_en": "Software Engineering",
        "institution": "Corporación Universitaria Iberoamericana",
        "period": "abr 2023 - sept 2025",
        "period_en": "Apr 2023 - Sep 2025",
        "note": "",
        "note_en": "",
    },
    {
        "kind": "academic",
        "order": 4,
        "title": "Técnico en Programación de Aplicaciones para Dispositivos Móviles",
        "title_en": "Technician in Mobile Application Programming",
        "institution": "SENA",
        "period": "feb 2021 - dic 2022",
        "period_en": "Feb 2021 - Dec 2022",
        "note": "",
        "note_en": "",
    },
    {
        "kind": "academic",
        "order": 5,
        "title": "Tecnólogo en Mecatrónica",
        "title_en": "Technologist in Mechatronics",
        "institution": "FCECEP",
        "period": "feb 2013 - abr 2016",
        "period_en": "Feb 2013 - Apr 2016",
        "note": "",
        "note_en": "",
    },
    {
        "kind": "teaching",
        "order": 1,
        "title": "Diplomado en Docencia Universitaria",
        "title_en": "Diploma in University Teaching",
        "institution": "Universidad Nacional de Colombia",
        "period": "may 2026",
        "period_en": "May 2026",
        "note": "",
        "note_en": "",
    },
    {
        "kind": "teaching",
        "order": 2,
        "title": "Docentes competentes en ambientes virtuales de aprendizaje - Ed. 4",
        "title_en": "Competent Teachers in Virtual Learning Environments - Ed. 4",
        "institution": "UNAD",
        "period": "jun 2026",
        "period_en": "Jun 2026",
        "note": "",
        "note_en": "",
    },
    {
        "kind": "teaching",
        "order": 3,
        "title": "Seminario Desarrollo de Habilidades para Hablar en Público",
        "title_en": "Seminar on Public Speaking Skills Development",
        "institution": "UAO",
        "period": "nov 2026",
        "period_en": "Nov 2026",
        "note": "",
        "note_en": "",
    },
]

SKILL_GROUPS = [
    {
        "order": 1,
        "name": "Docencia",
        "name_en": "Teaching",
        "detail": (
            "Diseño de clases virtuales y presenciales, evaluación en línea y "
            "aprendizaje basado en proyectos."
        ),
        "detail_en": (
            "Design of virtual and face-to-face classes, online assessment and "
            "project-based learning."
        ),
    },
    {
        "order": 2,
        "name": "Lenguajes y BD",
        "name_en": "Languages and Databases",
        "detail": (
            "Python, Django, FastAPI, Streamlit, SQL, HTML/CSS; PostgreSQL, SQLite."
        ),
        "detail_en": (
            "Python, Django, FastAPI, Streamlit, SQL, HTML/CSS; PostgreSQL, SQLite."
        ),
    },
    {
        "order": 3,
        "name": "Datos e IA",
        "name_en": "Data and AI",
        "detail": (
            "scikit-learn, Keras, Pandas, Power BI, AutoML y NLP "
            "(Hugging Face, pysentimiento)."
        ),
        "detail_en": (
            "scikit-learn, Keras, Pandas, Power BI, AutoML and NLP "
            "(Hugging Face, pysentimiento)."
        ),
    },
    {
        "order": 4,
        "name": "Cloud y DevOps",
        "name_en": "Cloud and DevOps",
        "detail": (
            "Azure (ML, AI Foundry, CLI), Kubernetes (AKS, Minikube), Docker, "
            "Railway, Linux/Bash y Git/GitHub."
        ),
        "detail_en": (
            "Azure (ML, AI Foundry, CLI), Kubernetes (AKS, Minikube), Docker, "
            "Railway, Linux/Bash and Git/GitHub."
        ),
    },
    {
        "order": 5,
        "name": "Ciberseguridad",
        "name_en": "Cybersecurity",
        "detail": (
            "Ethical Hacking, fundamentos de seguridad, cifrado (Fernet) y control "
            "de acceso por roles."
        ),
        "detail_en": (
            "Ethical Hacking, security fundamentals, encryption (Fernet) and "
            "role-based access control."
        ),
    },
    {
        "order": 6,
        "name": "IoT / Hardware",
        "name_en": "IoT / Hardware",
        "detail": "Arduino, sensores (MLX90640, IR) y OpenCV.",
        "detail_en": "Arduino, sensors (MLX90640, IR) and OpenCV.",
    },
]

TEACHING_AREAS = [
    {
        "kind": "area",
        "order": 1,
        "name": "Programación y desarrollo de software",
        "name_en": "Programming and software development",
        "detail": (
            "Python, Django, Streamlit, HTML/CSS, Git/GitHub y buenas prácticas "
            "de código."
        ),
        "detail_en": (
            "Python, Django, Streamlit, HTML/CSS, Git/GitHub and good coding "
            "practices."
        ),
    },
    {
        "kind": "area",
        "order": 2,
        "name": "Bases de datos",
        "name_en": "Databases",
        "detail": (
            "SQL, PostgreSQL, SQLite, modelado relacional, consultas y persistencia."
        ),
        "detail_en": (
            "SQL, PostgreSQL, SQLite, relational modeling, queries and persistence."
        ),
    },
    {
        "kind": "area",
        "order": 3,
        "name": "Inteligencia artificial y analítica",
        "name_en": "Artificial intelligence and analytics",
        "detail": (
            "Machine learning con scikit-learn y Keras, Pandas, Power BI y AutoML."
        ),
        "detail_en": (
            "Machine learning with scikit-learn and Keras, Pandas, Power BI and "
            "AutoML."
        ),
    },
    {
        "kind": "area",
        "order": 4,
        "name": "Ciberseguridad y cloud",
        "name_en": "Cybersecurity and cloud",
        "detail": (
            "Fundamentos de seguridad, ethical hacking, control de acceso, Azure, "
            "Docker y Kubernetes (AKS)."
        ),
        "detail_en": (
            "Security fundamentals, ethical hacking, access control, Azure, "
            "Docker and Kubernetes (AKS)."
        ),
    },
    {
        "kind": "area",
        "order": 5,
        "name": "Robótica educativa",
        "name_en": "Educational robotics",
        "detail": "Mecanismos, sensores y proyectos de construcción.",
        "detail_en": "Mechanisms, sensors and construction projects.",
    },
    {
        "kind": "virtual",
        "order": 1,
        "name": "Diseño de aulas virtuales",
        "name_en": "Virtual classroom design",
        "detail": (
            "Secuencias didácticas sincrónicas y asincrónicas, guías, recursos y "
            "rúbricas."
        ),
        "detail_en": (
            "Synchronous and asynchronous didactic sequences, guides, resources "
            "and rubrics."
        ),
    },
    {
        "kind": "virtual",
        "order": 2,
        "name": "Plataformas",
        "name_en": "Platforms",
        "detail": (
            "Moodle, Canvas, Google Classroom, Microsoft Teams, Zoom y Google Meet."
        ),
        "detail_en": (
            "Moodle, Canvas, Google Classroom, Microsoft Teams, Zoom and Google Meet."
        ),
    },
    {
        "kind": "virtual",
        "order": 3,
        "name": "Evaluación en línea",
        "name_en": "Online assessment",
        "detail": (
            "Actividades, retroalimentación formativa y seguimiento del aprendizaje."
        ),
        "detail_en": (
            "Activities, formative feedback and learning progress tracking."
        ),
    },
    {
        "kind": "virtual",
        "order": 4,
        "name": "Laboratorios remotos",
        "name_en": "Remote labs",
        "detail": "Proyectos integradores con Python, Django y Azure.",
        "detail_en": "Integrative projects with Python, Django and Azure.",
    },
]

PROJECTS = [
    {
        "match": {"title__icontains": "CASIN"},
        "data": {
            "order": 1,
            "title": "CASIN: Sistema de gestión de citas",
            "title_en": "CASIN: Appointment and Clinical Management System",
            "context": "Desarrollo full-stack · Django + PostgreSQL · 2026",
            "context_en": "Full-stack development · Django + PostgreSQL · 2026",
            "description": (
                "Plataforma web para el Comité de Asistencia Social Independiente "
                "de Yumbo que digitaliza la reserva de citas, la agenda de "
                "profesionales y el seguimiento clínico de pacientes. Reescritura "
                "completa de un prototipo en Streamlit, desplegada en Railway."
            ),
            "description_en": (
                "Web platform for the Comité de Asistencia Social Independiente de "
                "Yumbo that digitizes appointment booking, professional schedules "
                "and clinical patient follow-up. Complete rewrite of a Streamlit "
                "prototype, deployed on Railway."
            ),
            "url": "https://casin.javierhenao.com",
            "featured": True,
        },
    },
    {
        "match": {"title": "EmoScope"},
        "data": {
            "order": 2,
            "title": "EmoScope: análisis de sentimiento y emoción",
            "title_en": "EmoScope: sentiment and emotion analysis",
            "context": "Proyecto académico · UAO · Product Owner / Tech Lead",
            "context_en": "Academic project · UAO · Product Owner / Tech Lead",
            "description": (
                "Servicio de IA que clasifica sentimiento y emoción en comentarios "
                "en español y prioriza las quejas urgentes. Arquitectura de "
                "monolito modular con FastAPI + Pydantic, contrato HTTP versionado, "
                "UI mobile-first (Jinja2/Streamlit), SQLite y enmascarado de datos; "
                "integra modelos de Hugging Face (RoBERTuito/pysentimiento)."
            ),
            "description_en": (
                "AI service that classifies sentiment and emotion in Spanish "
                "comments and prioritizes urgent complaints. Modular monolith "
                "architecture with FastAPI + Pydantic, versioned HTTP contract, "
                "mobile-first UI (Jinja2/Streamlit), SQLite and data masking; "
                "integrates Hugging Face models (RoBERTuito/pysentimiento)."
            ),
            "url": "",
            "featured": True,
        },
    },
    {
        "match": {"title__icontains": "Churn"},
        "data": {
            "order": 3,
            "title": "Predicción de fuga de clientes (Churn)",
            "title_en": "Customer churn prediction",
            "context": "Machine learning · scikit-learn · Streamlit",
            "context_en": "Machine learning · scikit-learn · Streamlit",
            "description": (
                "Modelo de machine learning con pipelines de scikit-learn y "
                "GridSearchCV (F1 = 0.94, AUC = 0.98), desplegado como MVP en "
                "Streamlit; artículo en formato IEEE."
            ),
            "description_en": (
                "Machine learning model with scikit-learn pipelines and "
                "GridSearchCV (F1 = 0.94, AUC = 0.98), deployed as an MVP on "
                "Streamlit; IEEE-format paper."
            ),
            "url": "",
            "featured": False,
        },
    },
    {
        "match": {"title__icontains": "Laboratorios de Cloud"},
        "data": {
            "order": 4,
            "title": "Laboratorios de Cloud Computing",
            "title_en": "Cloud Computing Labs",
            "context": "Cloud y DevOps · Azure, AKS, Docker",
            "context_en": "Cloud and DevOps · Azure, AKS, Docker",
            "description": (
                "Clúster AKS con clasificador de imágenes ResNet-18 (PyTorch), "
                "clústeres LXD con balanceo HAProxy y proyecto AutoML de churn "
                "(AUC 0.85) en Azure."
            ),
            "description_en": (
                "AKS cluster with a ResNet-18 image classifier (PyTorch), LXD "
                "clusters with HAProxy load balancing and an AutoML churn project "
                "(AUC 0.85) on Azure."
            ),
            "url": "",
            "featured": False,
        },
    },
    {
        "match": {"title__icontains": "chequeo industrial"},
        "data": {
            "order": 5,
            "title": "App de lista de chequeo industrial (PTM)",
            "title_en": "Industrial checklist app (PTM)",
            "context": "Streamlit · SQLite · Python",
            "context_en": "Streamlit · SQLite · Python",
            "description": (
                "Aplicación Streamlit multipágina con SQLite, reportes PDF/Excel, "
                "captura de fotos y control de acceso por roles."
            ),
            "description_en": (
                "Multi-page Streamlit application with SQLite, PDF/Excel reports, "
                "photo capture and role-based access control."
            ),
            "url": "",
            "featured": False,
        },
    },
    {
        "match": {"title__icontains": "automatización industrial"},
        "data": {
            "order": 6,
            "title": "Propuesta de automatización industrial",
            "title_en": "Industrial automation proposal",
            "context": "IoT · Arduino · Sensores IR",
            "context_en": "IoT · Arduino · IR sensors",
            "description": (
                "Sistema de detección de atascos con Arduino y sensor IR, lógica de "
                "máquina de estados y documentación con diagramas de circuito."
            ),
            "description_en": (
                "Jam detection system with Arduino and an IR sensor, state machine "
                "logic and documentation with circuit diagrams."
            ),
            "url": "",
            "featured": False,
        },
    },
    {
        "match": {"title": "Portafolio Personal"},
        "data": {
            "order": 7,
            "title": "Portafolio Personal",
            "title_en": "Personal Portfolio",
            "context": "Django · PostgreSQL · Railway",
            "context_en": "Django · PostgreSQL · Railway",
            "description": (
                "Portafolio personal desarrollado con Django y desplegado en Railway."
            ),
            "description_en": (
                "Personal portfolio built with Django and deployed on Railway."
            ),
            "url": "https://javierhenao.com",
            "featured": True,
        },
    },
    {
        "match": {"title": "Proyecto Web App"},
        "data": {
            "order": 8,
            "title": "Proyecto Web App",
            "title_en": "Web App Project",
            "context": "Python · Django",
            "context_en": "Python · Django",
            "description": (
                "Aplicación web para gestión de pedidos y tienda (en construcción)."
            ),
            "description_en": (
                "Web application for order and store management (under construction)."
            ),
            "url": "https://github.com/javier-henao/ProyectoWeb.git",
            "featured": False,
        },
    },
]


def sync_cv_content(apps, schema_editor):
    Profile = apps.get_model("portfolio", "Profile")
    Project = apps.get_model("portfolio", "Project")
    Experience = apps.get_model("portfolio", "Experience")
    Certification = apps.get_model("portfolio", "Certification")
    Education = apps.get_model("portfolio", "Education")
    SkillGroup = apps.get_model("portfolio", "SkillGroup")
    TeachingArea = apps.get_model("portfolio", "TeachingArea")

    for site in Profile.objects.all():
        updates = dict(PROFILE_FIELDS)
        if site.cv and not default_storage.exists(site.cv.name):
            updates["cv"] = ""
        if site.cv_en and not default_storage.exists(site.cv_en.name):
            updates["cv_en"] = ""
        Profile.objects.filter(pk=site.pk).update(**updates)

    Experience.objects.all().delete()
    for item in EXPERIENCE:
        Experience.objects.create(**item)

    Certification.objects.all().delete()
    for item in CERTIFICATIONS:
        Certification.objects.create(**item)

    Education.objects.all().delete()
    for item in EDUCATION:
        Education.objects.create(**item)

    SkillGroup.objects.all().delete()
    for item in SKILL_GROUPS:
        SkillGroup.objects.create(**item)

    TeachingArea.objects.all().delete()
    for item in TEACHING_AREAS:
        TeachingArea.objects.create(**item)

    for spec in PROJECTS:
        data = dict(spec["data"])
        project = Project.objects.filter(**spec["match"]).first()
        if project is None:
            Project.objects.create(**data)
        else:
            for field, value in data.items():
                setattr(project, field, value)
            project.save()


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0016_education_skillgroup_teachingarea_and_more"),
    ]

    operations = [
        migrations.RunPython(sync_cv_content, migrations.RunPython.noop),
    ]
