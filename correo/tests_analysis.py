import io
import tempfile
import zipfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from . import analysis, sanitize
from .models import AdjuntoEntrante, EventoCalendario, MensajeEntrante

User = get_user_model()


class SanitizeTests(TestCase):
    def test_incoming_strips_scripts_handlers_and_styles(self):
        raw = (
            '<style>body{display:none}</style>'
            '<p style="position:fixed" onclick="evil()">Hola <strong>Javier</strong></p>'
            '<script>alert(1)</script><iframe src="https://evil"></iframe>'
            '<a href="javascript:alert(1)">malo</a>'
            '<a href="https://example.org">bueno</a>'
        )
        cleaned = sanitize.incoming_body_to_html(raw)
        self.assertNotIn("<script", cleaned)
        self.assertNotIn("<style", cleaned)
        self.assertNotIn("onclick", cleaned)
        self.assertNotIn("position:fixed", cleaned)
        self.assertNotIn("javascript:", cleaned)
        self.assertIn("<strong>Javier</strong>", cleaned)
        self.assertIn('target="_blank"', cleaned)
        self.assertIn('rel="noopener noreferrer nofollow"', cleaned)

    def test_incoming_blocks_remote_images_keeps_data(self):
        raw = (
            '<p><img src="https://tracker.example/pixel.png" alt="tracking"></p>'
            '<p><img src="data:image/png;base64,AAAA" alt="inline"></p>'
            '<p><img src="cid:abc" alt="cid"></p>'
        )
        cleaned = sanitize.incoming_body_to_html(raw)
        self.assertNotIn('<img src="https://tracker.example/pixel.png"', cleaned)
        self.assertIn('data-remote-src="https://tracker.example/pixel.png"', cleaned)
        # data: y cid: no se cargan automáticamente en HTML entrante
        self.assertNotIn("data:image", cleaned)
        self.assertNotIn("cid:abc", cleaned)
        self.assertIn('alt="inline"', cleaned)

    def test_incoming_keeps_safe_layout_styles_and_table_attrs(self):
        raw = (
            '<table width="600" cellpadding="0" style="width:600px;position:fixed">'
            '<tr><td style="padding:16px;background-color:#f4f4f4;'
            'background-image:url(https://evil.example/x.png)">Hola</td></tr></table>'
        )
        cleaned = sanitize.incoming_body_to_html(raw)
        self.assertIn('width="600"', cleaned)
        self.assertIn("padding:16px", cleaned)
        self.assertIn("background-color:#f4f4f4", cleaned)
        self.assertNotIn("position", cleaned)
        self.assertNotIn("background-image", cleaned)
        self.assertNotIn("url(", cleaned)

    def test_incoming_falls_back_to_plain_text_linkified(self):
        cleaned = sanitize.incoming_body_to_html("", "Hola\n\nVisita https://example.org y escríbeme.")
        self.assertIn("<p>Hola</p>", cleaned)
        self.assertIn('href="https://example.org"', cleaned)

    def test_outgoing_filters_css_and_scripts(self):
        raw = (
            '<p style="color: #ff0000; position: fixed; background-color: yellow">Hola</p>'
            '<script>alert(1)</script>'
            '<a href="https://example.org" style="color:#112233" onclick="x()">Enlace</a>'
            '<a href="javascript:alert(1)">malo</a>'
        )
        cleaned = sanitize.sanitize_outgoing_html(raw)
        self.assertNotIn("<script", cleaned)
        self.assertNotIn("onclick", cleaned)
        self.assertNotIn("position", cleaned)
        self.assertIn("color:#ff0000", cleaned.replace(" ", ""))
        self.assertIn("background-color:yellow", cleaned.replace(" ", ""))
        self.assertNotIn("javascript:", cleaned)
        self.assertIn('rel="noopener noreferrer nofollow"', cleaned)
        self.assertIn("font-family:Arial", cleaned)

    def test_html_to_text(self):
        text = sanitize.html_to_text("<p>Hola <strong>Javier</strong></p><ul><li>Uno</li><li>Dos</li></ul>")
        self.assertIn("Hola Javier", text)
        self.assertIn("- Uno", text)
        self.assertIn("- Dos", text)


class AnalysisTests(TestCase):
    def setUp(self):
        self.cv = Path(__file__).resolve().parent.parent / "portfolio/static/portfolio/Javier_Henao_CV_Docencia.pdf"

    def test_pdf_real_cv(self):
        data = analysis.analyze_bytes(self.cv.read_bytes(), "cv.pdf", "application/pdf")
        self.assertEqual(data["categoria"], "documento")
        self.assertEqual(data["tipo_detectado"], "application/pdf")
        self.assertEqual(data["metadatos"]["paginas"], 2)
        self.assertIn("JAVIER HENAO", data["texto"])
        self.assertTrue(data["coincide_tipo"])
        self.assertEqual(data["avisos"], [])

    def test_text_csv_table(self):
        data = analysis.analyze_bytes("nombre,edad\nAda,36\nBob,40\n".encode(), "datos.csv", "text/csv")
        self.assertEqual(data["categoria"], "texto tabular")
        self.assertEqual(data["metadatos"]["filas"], 3)
        self.assertEqual(data["vista_previa"]["tipo"], "tabla")
        self.assertEqual(data["vista_previa"]["filas"][1], ["Ada", "36"])
        txt = analysis.analyze_bytes(b"Hola mundo\nsegunda linea", "nota.txt", "text/plain")
        self.assertEqual(txt["categoria"], "texto")
        self.assertIn("Hola mundo", txt["texto"])

    def test_image_metadata(self):
        buf = io.BytesIO()
        Image.new("RGB", (32, 16), "red").save(buf, format="PNG")
        data = analysis.analyze_bytes(buf.getvalue(), "foto.png", "image/png")
        self.assertEqual(data["categoria"], "imagen")
        self.assertEqual(data["metadatos"]["ancho"], 32)
        self.assertEqual(data["metadatos"]["alto"], 16)
        self.assertEqual(data["tipo_detectado"], "image/png")

    def test_zip_lists_and_warns_dangerous(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("documentos/nota.txt", "hola")
            zf.writestr("programa.exe", "MZ")
        data = analysis.analyze_bytes(buf.getvalue(), "paquete.zip", "application/zip")
        self.assertEqual(data["categoria"], "archivo comprimido")
        self.assertEqual(data["metadatos"]["entradas"], 2)
        self.assertTrue(any(a["nivel"] == "alto" and "programa.exe" in a["mensaje"] for a in data["avisos"]))

    def test_docx_xlsx_pptx_extraction(self):
        from docx import Document
        from openpyxl import Workbook
        from pptx import Presentation

        doc = Document()
        doc.add_paragraph("Hola desde Word")
        table = doc.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "Celda A"
        table.rows[0].cells[1].text = "Celda B"
        buf = io.BytesIO()
        doc.save(buf)
        data = analysis.analyze_bytes(buf.getvalue(), "carta.docx", "application/octet-stream")
        self.assertEqual(data["categoria"], "documento")
        self.assertIn("Hola desde Word", data["texto"])
        self.assertIn("Celda A", data["texto"])
        self.assertFalse(any("no coincide" in a["mensaje"] for a in data["avisos"]))

        wb = Workbook()
        ws = wb.active
        ws.title = "Ventas"
        ws.append(["Producto", "Total"])
        ws.append(["Libro", 120])
        buf = io.BytesIO()
        wb.save(buf)
        data = analysis.analyze_bytes(buf.getvalue(), "ventas.xlsx", "application/octet-stream")
        self.assertEqual(data["categoria"], "hoja de cálculo")
        self.assertIn("Ventas", data["metadatos"]["hojas"])
        self.assertIn("Libro", data["texto"])

        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = "Presentación de prueba"
        buf = io.BytesIO()
        prs.save(buf)
        data = analysis.analyze_bytes(buf.getvalue(), "charla.pptx", "application/octet-stream")
        self.assertEqual(data["categoria"], "presentación")
        self.assertIn("Presentación de prueba", data["texto"])

    def test_ics_events(self):
        ics = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:1\r\n"
            "DTSTART:20261230T150000Z\r\nDTEND:20261230T160000Z\r\n"
            "SUMMARY:Reunión de prueba\r\nLOCATION:Sala 1\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        ).encode()
        data = analysis.analyze_bytes(ics, "invitacion.ics", "text/calendar")
        self.assertEqual(data["categoria"], "calendario")
        self.assertEqual(len(data["eventos_ics"]), 1)
        ev = data["eventos_ics"][0]
        self.assertEqual(ev["titulo"], "Reunión de prueba")
        self.assertEqual(ev["ubicacion"], "Sala 1")

    def test_dangerous_macro_and_mismatch_warnings(self):
        exe = analysis.analyze_bytes(b"MZ...", "instalar.exe", "application/octet-stream")
        self.assertTrue(any(a["nivel"] == "alto" for a in exe["avisos"]))
        macro = analysis.analyze_bytes(b"cualquier cosa", "macro.docm", "application/octet-stream")
        self.assertTrue(any("macros" in a["mensaje"].lower() for a in macro["avisos"]))
        fake_pdf = analysis.analyze_bytes(b"solo texto plano", "falso.pdf", "application/pdf")
        self.assertTrue(any("no coincide" in a["mensaje"] for a in fake_pdf["avisos"]))


@override_settings(RESEND_INBOX_API_KEY="", RESEND_INBOX_ID="")
class AnalyzerAndIcsViewsTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.override = override_settings(PRIVATE_MAIL_ROOT=Path(self.tmp.name))
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.admin = User.objects.create_superuser("root", "root@example.com", "Clave-Muy-Segura-123")
        self.client.force_login(self.admin)

    def test_upload_csv_analysis(self):
        upload = io.BytesIO(b"a,b\n1,2\n")
        upload.name = "mini.csv"
        response = self.client.post("/panel/archivos/", {"archivo": upload})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Resultado: mini.csv")
        self.assertContains(response, "CSV con 2 filas")
        self.assertNotIn("mini.csv", [str(p) for p in Path(self.tmp.name).rglob("*")])

    def test_upload_too_large(self):
        with override_settings(PRIVATE_MAIL_MAX_BYTES=5):
            upload = io.BytesIO(b"1234567890")
            upload.name = "grande.txt"
            response = self.client.post("/panel/archivos/", {"archivo": upload})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "supera el límite")

    def test_import_ics_from_attachment(self):
        msg = MensajeEntrante.objects.create(asunto="Invitación", remitente="ada@example.org")
        rel = "inbound/ics/invitacion.ics"
        path = Path(self.tmp.name) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:9\r\n"
            "DTSTART:20261231T140000Z\r\nDTEND:20261231T150000Z\r\n"
            "SUMMARY:Cierre de año\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n",
            encoding="utf-8",
        )
        adj = AdjuntoEntrante.objects.create(
            mensaje=msg, nombre="invitacion.ics", content_type="text/calendar", tamano=100, ruta=rel
        )
        response = self.client.get(f"/panel/archivos/?adjunto={adj.pk}")
        self.assertContains(response, "Importar al calendario")
        response = self.client.post(f"/panel/correo/adjunto/{adj.pk}/importar-ics/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("correo:calendario"))
        ev = EventoCalendario.objects.get()
        self.assertEqual(ev.titulo, "Cierre de año")
        self.assertIn("Importado de invitacion.ics", ev.hilo_asunto)
