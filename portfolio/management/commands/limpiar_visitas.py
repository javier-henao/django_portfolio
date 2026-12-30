"""Elimina visitas públicas antiguas según la retención configurada."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from portfolio.models import VisitaPublica


class Command(BaseCommand):
    help = (
        "Borra registros de VisitaPublica con más de VISITAS_RETENCION_DIAS "
        "días (90 por defecto). No toca ningún otro dato del sitio."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias",
            type=int,
            default=None,
            help="Días de retención (por defecto VISITAS_RETENCION_DIAS).",
        )

    def handle(self, *args, **options):
        dias = (
            options["dias"]
            if options["dias"] is not None
            else int(settings.VISITAS_RETENCION_DIAS)
        )
        if dias < 1:
            self.stderr.write("Los días de retención deben ser al menos 1.")
            return
        limite = timezone.now() - timedelta(days=dias)
        antiguas = VisitaPublica.objects.filter(visitado_en__lt=limite)
        total = antiguas.count()
        antiguas.delete()
        self.stdout.write(
            self.style.SUCCESS(
                f"Se eliminaron {total} visita{'s' if total != 1 else ''} "
                f"con más de {dias} días."
            )
        )
