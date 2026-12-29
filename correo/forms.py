from django import forms
from django.utils import timezone

from .models import Contacto, EventoCalendario, Tarea


class ContactoForm(forms.ModelForm):
    class Meta:
        model = Contacto
        fields = ["nombre", "email", "telefono", "organizacion", "etiquetas", "notas", "favorito"]
        widgets = {
            "notas": forms.Textarea(attrs={"rows": 4}),
        }
        labels = {"email": "Correo electrónico"}


class TareaForm(forms.ModelForm):
    class Meta:
        model = Tarea
        fields = ["titulo", "notas", "vence", "prioridad", "contacto", "hilo_id", "hilo_asunto"]
        widgets = {
            "vence": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notas": forms.Textarea(attrs={"rows": 3}),
            "hilo_id": forms.HiddenInput(),
            "hilo_asunto": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contacto"].required = False
        self.fields["contacto"].queryset = Contacto.objects.all()
        self.fields["vence"].input_formats = ["%Y-%m-%d"]
        self.fields["hilo_id"].required = False
        self.fields["hilo_asunto"].required = False


class EventoForm(forms.ModelForm):
    class Meta:
        model = EventoCalendario
        fields = ["titulo", "descripcion", "ubicacion", "inicio", "fin", "todo_el_dia", "contacto", "hilo_id", "hilo_asunto"]
        widgets = {
            "inicio": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "fin": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "hilo_id": forms.HiddenInput(),
            "hilo_asunto": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["contacto"].required = False
        self.fields["contacto"].queryset = Contacto.objects.all()
        self.fields["fin"].required = False
        for name in ("inicio", "fin"):
            self.fields[name].input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"]
        self.fields["hilo_id"].required = False
        self.fields["hilo_asunto"].required = False
        for name in ("inicio", "fin"):
            if self.initial.get(name) and hasattr(self.initial[name], "tzinfo"):
                self.initial[name] = timezone.localtime(self.initial[name]).strftime("%Y-%m-%dT%H:%M")
        if self.instance and self.instance.pk:
            if self.instance.inicio:
                self.initial["inicio"] = timezone.localtime(self.instance.inicio).strftime("%Y-%m-%dT%H:%M")
            if self.instance.fin:
                self.initial["fin"] = timezone.localtime(self.instance.fin).strftime("%Y-%m-%dT%H:%M")

    def clean(self):
        cleaned = super().clean()
        inicio = cleaned.get("inicio")
        fin = cleaned.get("fin")
        if inicio and fin and fin < inicio:
            self.add_error("fin", "El fin debe ser posterior al inicio.")
        return cleaned
