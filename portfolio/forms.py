from django import forms


class ContactForm(forms.Form):
    name = forms.CharField(
        max_length=80,
        label="Nombre",
        widget=forms.TextInput(attrs={"autocomplete": "name"}),
    )
    email = forms.EmailField(
        max_length=120,
        label="Correo",
        widget=forms.EmailInput(attrs={"autocomplete": "email"}),
    )
    message = forms.CharField(
        max_length=2000,
        label="Mensaje",
        widget=forms.Textarea(attrs={"rows": 6}),
    )
    # Campo trampa: los humanos no lo ven; si llega relleno, no se envía nada.
    website = forms.CharField(required=False, label="")
