from django.db import migrations

TRANSLATIONS = {
    "Bienvenido al blog": (
        "Welcome to the blog",
        (
            "This is the first post on the blog. Here I will share content about "
            "software development, cybersecurity and artificial intelligence."
        ),
    ),
}


def forwards(apps, schema_editor):
    Post = apps.get_model("blog", "Post")
    for title, (title_en, description_en) in TRANSLATIONS.items():
        Post.objects.filter(title=title, title_en="").update(
            title_en=title_en, description_en=description_en
        )


def backwards(apps, schema_editor):
    Post = apps.get_model("blog", "Post")
    Post.objects.filter(
        title_en__in=[v[0] for v in TRANSLATIONS.values()]
    ).update(title_en="", description_en="")


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0003_post_description_en_post_title_en"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
