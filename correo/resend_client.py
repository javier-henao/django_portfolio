"""Cliente mínimo de la API de Resend Inboxes usando solo la biblioteca estándar."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings


class ResendError(Exception):
    def __init__(self, message, status=None, code=""):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


def is_configured() -> bool:
    return bool(settings.RESEND_INBOX_API_KEY and settings.RESEND_INBOX_ID)


def _seg(value) -> str:
    return urllib.parse.quote(str(value), safe="@+")


class ResendClient:
    def __init__(self, api_key=None, inbox_id=None, base_url=None, timeout=20):
        self.api_key = api_key or settings.RESEND_INBOX_API_KEY
        self.inbox_id = inbox_id or settings.RESEND_INBOX_ID
        self.base_url = (base_url or settings.RESEND_API_BASE).rstrip("/")
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.inbox_id)

    def _request(self, method, path, params=None, payload=None, timeout=None):
        if not self.api_key:
            raise ResendError("Falta configurar RESEND_INBOX_API_KEY.", code="not_configured")
        url = f"{self.base_url}{path}"
        if params:
            clean = {k: v for k, v in params.items() if v not in (None, "")}
            if clean:
                url += "?" + urllib.parse.urlencode(clean)
        data = None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "javierhenao-portfolio/1.0",
        }
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as response:
                raw = response.read().decode("utf-8") or "{}"
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            message = detail[:300]
            code = ""
            try:
                parsed = json.loads(detail)
                message = parsed.get("message") or parsed.get("error") or message
                code = parsed.get("name") or parsed.get("code") or ""
            except Exception:  # noqa: BLE001
                pass
            raise ResendError(
                f"Resend respondió HTTP {exc.code}: {message}",
                status=exc.code,
                code=code,
            ) from exc
        except Exception as exc:  # noqa: BLE001
            raise ResendError(f"No se pudo contactar Resend: {exc}") from exc

    def _inbox_path(self, suffix=""):
        return f"/inboxes/{_seg(self.inbox_id)}{suffix}"

    # Inbox
    def get_inbox(self):
        return self._request("GET", self._inbox_path())

    # Threads
    def list_threads(self, folder="inbox", label="", read=None, limit=30, after=None, before=None):
        params = {
            "folders": folder,
            "labels": label,
            "read": "true" if read is True else ("false" if read is False else None),
            "limit": limit,
            "after": after,
            "before": before,
        }
        return self._request("GET", self._inbox_path("/threads"), params=params)

    def search_threads(self, query="", folder="", label="", read=None, limit=30):
        params = {
            "query": query,
            "folders": folder,
            "labels": label,
            "read": "true" if read is True else ("false" if read is False else None),
            "limit": limit,
        }
        return self._request("GET", self._inbox_path("/threads/search"), params=params)

    def get_thread(self, thread_id):
        return self._request("GET", self._inbox_path(f"/threads/{_seg(thread_id)}"))

    def update_thread(self, thread_id, **fields):
        return self._request(
            "PATCH", self._inbox_path(f"/threads/{_seg(thread_id)}"), payload=fields
        )

    def delete_thread(self, thread_id):
        return self._request("DELETE", self._inbox_path(f"/threads/{_seg(thread_id)}"))

    def list_thread_emails(self, thread_id):
        return self._request(
            "GET", self._inbox_path(f"/threads/{_seg(thread_id)}/emails")
        )

    def get_thread_email(self, thread_id, email_id):
        return self._request(
            "GET",
            self._inbox_path(f"/threads/{_seg(thread_id)}/emails/{_seg(email_id)}"),
        )

    def set_thread_labels(self, thread_id, label_ids):
        return self._request(
            "PUT",
            self._inbox_path(f"/threads/{_seg(thread_id)}/labels"),
            payload={"labels": list(label_ids)},
        )

    # Labels
    def list_labels(self):
        return self._request("GET", self._inbox_path("/labels"))

    def create_label(self, name, color="#E39A4C"):
        return self._request(
            "POST", self._inbox_path("/labels"), payload={"name": name, "color": color}
        )

    def delete_label(self, label_id):
        return self._request("DELETE", self._inbox_path(f"/labels/{_seg(label_id)}"))

    # Drafts
    def create_draft(self, *, to=None, cc=None, bcc=None, subject=None, html=None, text=None,
                     attachments=None, thread_id=None, reply_to_email_id=None):
        payload = {}
        for key, value in (
            ("to", to),
            ("cc", cc),
            ("bcc", bcc),
            ("subject", subject),
            ("html", html),
            ("text", text),
            ("attachments", attachments),
            ("thread_id", thread_id),
            ("reply_to_email_id", reply_to_email_id),
        ):
            if value not in (None, "", []):
                payload[key] = value
        return self._request("POST", self._inbox_path("/drafts"), payload=payload)

    def update_draft(self, draft_id, **fields):
        payload = {k: v for k, v in fields.items() if v is not None}
        return self._request(
            "PATCH", self._inbox_path(f"/drafts/{_seg(draft_id)}"), payload=payload
        )

    def send_draft(self, draft_id, headers=None):
        payload = {"headers": headers} if headers else None
        return self._request(
            "POST",
            self._inbox_path(f"/drafts/{_seg(draft_id)}/send"),
            payload=payload,
        )

    def get_email(self, email_id):
        return self._request("GET", f"/emails/{_seg(email_id)}")

    def delete_draft(self, draft_id):
        return self._request("DELETE", self._inbox_path(f"/drafts/{_seg(draft_id)}"))

    def list_drafts(self, limit=30):
        return self._request("GET", self._inbox_path("/drafts"), params={"limit": limit})

    # Reply / forward
    def reply(self, thread_id, email_id, *, html=None, text=None, cc=None, bcc=None, attachments=None):
        payload = {}
        for key, value in (
            ("html", html),
            ("text", text),
            ("cc", cc),
            ("bcc", bcc),
            ("attachments", attachments),
        ):
            if value not in (None, "", []):
                payload[key] = value
        return self._request(
            "POST",
            self._inbox_path(
                f"/threads/{_seg(thread_id)}/emails/{_seg(email_id)}/reply"
            ),
            payload=payload,
        )

    def forward(self, thread_id, email_id, *, to, cc=None, bcc=None, html=None, text=None,
                subject=None, attachments=None, headers=None):
        payload = {"to": to}
        for key, value in (
            ("cc", cc),
            ("bcc", bcc),
            ("html", html),
            ("text", text),
            ("subject", subject),
            ("attachments", attachments),
            ("headers", headers),
        ):
            if value not in (None, "", []):
                payload[key] = value
        return self._request(
            "POST",
            self._inbox_path(
                f"/threads/{_seg(thread_id)}/emails/{_seg(email_id)}/forward"
            ),
            payload=payload,
        )

    # Quota metrics (requiere clave con acceso de lectura)
    def metrics(self, *, start_date, end_date, timezone_name="UTC", metrics=("sent", "received")):
        params = {
            "start_date": start_date,
            "end_date": end_date,
            "timezone": timezone_name,
            "metrics": ",".join(metrics),
        }
        return self._request("GET", "/emails/metrics", params=params)


def client():
    return ResendClient()
