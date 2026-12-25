from django.db import migrations

REPOS = [
    (
        {"title__icontains": "EmoScope"},
        "https://github.com/javier-henao/emoscope",
    ),
    (
        {"title__icontains": "Churn"},
        "https://github.com/javier-henao/churn_predictor",
    ),
    (
        {"title__icontains": "chequeo industrial"},
        "https://github.com/javier-henao/ptm",
    ),
    (
        {"title": "Portafolio Personal"},
        "https://github.com/javier-henao/django_portfolio",
    ),
]


def add_repo_links(apps, schema_editor):
    Project = apps.get_model("portfolio", "Project")
    for lookup, repo_url in REPOS:
        Project.objects.filter(**lookup).update(repo_url=repo_url)

    web_app = Project.objects.filter(title="Proyecto Web App").first()
    if web_app is not None:
        repo_url = (
            web_app.url.removesuffix(".git")
            if "github.com" in (web_app.url or "")
            else "https://github.com/javier-henao/ProyectoWeb"
        )
        Project.objects.filter(pk=web_app.pk).update(repo_url=repo_url, url="")


class Migration(migrations.Migration):
    dependencies = [
        ("portfolio", "0018_project_repo_url_alter_project_url"),
    ]

    operations = [
        migrations.RunPython(add_repo_links, migrations.RunPython.noop),
    ]
