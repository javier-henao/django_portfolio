"""Elimina copias locales antiguas de correo entrante y sus adjuntos."""

from __future__ import annotations

import shutil
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from correo import mime
from correo.models import MensajeEntrante


class Command(BaseCommand):
    help = (
        "Borra mensajes entrantes (copia local privada) y sus adjuntos con más "
        "de PRIVATE_MAIL_RETENTION_DAYS días. No toca Resend ni tu correo personal."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--dias",
            type=int,
            default=None,
            help="Días de retención (por defecto PRIVATE_MAIL_RETENTION_DAYS).",
        )

    def handle(self, *args, **options):
        dias = options["dias"] if options["dias"] is not None else settings.PRIVATE_MAIL_RETENTION_DAYS
        if dias < 1:
            self.stderr.write("Los días de retención deben ser al menos 1.")
            return
        limite = timezone.now() - timedelta(days=dias)
        antiguos = MensajeEntrante.objects.filter(creado__lt=limite)
        total = 0
        for mensaje in antiguos.iterator():
            rutas = [mensaje.archivo_crudo] + list(mensaje.adjuntos.values_list("ruta", flat=True))
            for rel in rutas:
                if not rel:
                    continue
                try:
                    path = mime.safe_join(rel)
                except ValueError:
                    continue
                if path.is_file():
                    path.unlink(missing_ok=True)
            # Borra la carpeta inbound/<uuid> si quedó vacía
            if mensaje.archivo_crudo:
                try:
                    parent = mime.safe_join(mensaje.archivo_crudo).parent
                    root = mime.private_root().resolve()
                    if parent != root and root in parent.parents and parent.exists() and not any(parent.iterdir()):
                        shutil.rmtree(parent, ignore_errors=True)
                except Exception:  # noqa: BLE001
                    pass
            mensaje.delete()
            total += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Se eliminaron {total} mensaje{'s' if total != 1 else ''} con más de {dias} días."
            )
        )
