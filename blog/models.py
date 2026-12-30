import datetime

from django.db import models
from django.db.models.fields import CharField, DateField, TextField
from django.db.models.fields.files import ImageField

# Create your models here.


class Post(models.Model):
    title = CharField(max_length=100)
    title_en = CharField("título (inglés)", max_length=100, blank=True, default="")
    description = TextField()
    description_en = TextField("descripción (inglés)", blank=True, default="")
    image = ImageField(upload_to='blog/images')
    date = DateField(default=datetime.date.today)

    def __str__(self):
        return self.title
