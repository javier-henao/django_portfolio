from django import forms
from django.utils.translation import gettext_lazy as _


class ContactForm(forms.Form):
    name = forms.CharField(
        max_length=80,
        label=_("Nombre"),
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        max_length=120,
        label=_("Correo"),
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    message = forms.CharField(
        max_length=2000,
        label=_("Mensaje"),
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    # Campo trampa: los humanos no lo ven; si llega relleno, no se envía nada.
    website = forms.CharField(required=False, label="")
