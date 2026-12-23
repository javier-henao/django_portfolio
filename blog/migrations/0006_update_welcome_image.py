from django.db import migrations

OLD_IMAGE = "blog/images/Proyecto_en_construccion.jpg"
NEW_IMAGE = "blog/images/bienvenido.jpg"
TITLES = ["Bienvenido al blog", "Welcome to the blog"]


def forwards(apps, schema_editor):
    Post = apps.get_model("blog", "Post")
    Post.objects.filter(title__in=TITLES, image=OLD_IMAGE).update(image=NEW_IMAGE)


def backwards(apps, schema_editor):
    Post = apps.get_model("blog", "Post")
    Post.objects.filter(title__in=TITLES, image=NEW_IMAGE).update(image=OLD_IMAGE)


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0005_alter_post_date"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
