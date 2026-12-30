"""Etiquetas de plantilla para campos de formulario accesibles del panel."""

from django import template

register = template.Library()


@register.inclusion_tag("correo/_field.html")
def panel_field(field, help_text=None):
    """Renderiza etiqueta, control, ayuda y errores asociados por ARIA.

    Añade ``aria-describedby`` apuntando a la ayuda y al primer error, y
    ``aria-invalid="true"`` cuando el campo tiene errores de validación.
    Mantiene el widget original del formulario (incluidos sus atributos).
    """
    widget = field.field.widget
    widget_type = getattr(widget, "input_type", "")
    es_checkbox = widget_type == "checkbox"
    ayuda = field.help_text if help_text is None else help_text
    error_id = f"{field.auto_id}_error" if field.errors else ""
    help_id = f"{field.auto_id}_helptext" if ayuda else ""
    ids = [part for part in (help_id, error_id) if part]
    attrs = {}
    if ids:
        attrs["aria-describedby"] = " ".join(ids)
    if field.errors:
        attrs["aria-invalid"] = "true"
    widget_html = field.as_widget(attrs=attrs) if attrs else field.as_widget()
    return {
        "field": field,
        "widget_html": widget_html,
        "es_checkbox": es_checkbox,
        "ayuda": ayuda,
        "help_id": help_id,
        "error_id": error_id,
        "errores": list(field.errors),
    }
