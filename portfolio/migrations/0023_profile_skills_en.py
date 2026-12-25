from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("portfolio", "0022_alter_profile_hero_sentence_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="profile",
            name="skills_en",
            field=models.CharField(
                blank=True,
                default=(
                    "Python, Django, FastAPI, SQL, PostgreSQL, Power BI, "
                    "Machine Learning, Cybersecurity, Virtual teaching"
                ),
                help_text=(
                    "Lista en inglés para knowsAbout del JSON-LD en las páginas "
                    "/en/. Si queda vacía, se usa la lista en español."
                ),
                max_length=300,
                verbose_name="habilidades (JSON-LD, inglés)",
            ),
        ),
    ]
