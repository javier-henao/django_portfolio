import re

from django import forms
from django.utils.translation import gettext_lazy as _

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$"
)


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
        error_messages={
            "invalid": _(
                "Introduce un correo válido, por ejemplo nombre@dominio.com."
            )
        },
    )
    message = forms.CharField(
        max_length=2000,
        label=_("Mensaje"),
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    # Campo trampa: los humanos no lo ven; si llega relleno, no se envía nada.
    website = forms.CharField(required=False, label="")

    def clean_email(self):
        """Exige un correo con dominio y extensión válidos (no solo texto)."""
        email = self.cleaned_data["email"].strip()
        if not EMAIL_PATTERN.fullmatch(email):
            raise forms.ValidationError(
                _(
                    "Introduce un correo válido, por ejemplo "
                    "nombre@dominio.com."
                )
            )
        return email
