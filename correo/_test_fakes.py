"""Dobles de prueba para la API de Resend Inboxes."""

from __future__ import annotations

import copy


class FakeResend:
    configured = True

    def __init__(self):
        self.labels = [
            {"id": "lbl-1", "name": "Clientes", "color": "#E39A4C"},
            {"id": "lbl-2", "name": "Urgente", "color": "#E93D82"},
        ]
        self.threads = [
            {
                "id": "th-1",
                "subject": "Consulta de proyecto",
                "from": "Ada Lovelace <ada@example.org>",
                "to": ["contacto@javierhenao.com"],
                "cc": [],
                "bcc": [],
                "labels": [copy.deepcopy(self.labels[0])],
                "email_count": 2,
                "has_attachment": True,
                "has_draft": False,
                "read": False,
                "received_at": "2026-12-29T15:30:00.000Z",
                "folder": "inbox",
            },
            {
                "id": "th-2",
                "subject": "Sin asunto",
                "from": "otro@example.org",
                "to": ["contacto@javierhenao.com"],
                "cc": [],
                "bcc": [],
                "labels": [],
                "email_count": 1,
                "has_attachment": False,
                "has_draft": False,
                "read": True,
                "received_at": "2026-12-28T10:00:00.000Z",
                "folder": "inbox",
            },
        ]
        self.emails = {
            "th-1": [
                {
                    "id": "em-1",
                    "thread_id": "th-1",
                    "direction": "inbound",
                    "from": "Ada Lovelace <ada@example.org>",
                    "to": ["contacto@javierhenao.com"],
                    "cc": [],
                    "bcc": [],
                    "reply_to": ["ada@example.org"],
                    "subject": "Consulta de proyecto",
                    "message_id": "<msg-1@example.org>",
                    "html": (
                        '<p>Hola Javier, <a href="https://example.org">aquí</a> va la propuesta.</p>'
                        '<p><img src="https://tracker.example/pixel.png" alt="pixel"></p>'
                        '<script>alert(1)</script><p onclick="evil()">Texto</p>'
                    ),
                    "text": "Hola Javier, va la propuesta.",
                    "attachments": [
                        {"id": "att-1", "filename": "propuesta.pdf", "size": 1234},
                        {"id": "att-2", "filename": "extra.docx", "size": 4321},
                    ],
                    "read": False,
                    "received_at": "2026-12-29T15:30:00.000Z",
                },
                {
                    "id": "em-2",
                    "thread_id": "th-1",
                    "direction": "outbound",
                    "from": "Javier Henao <contacto@javierhenao.com>",
                    "to": ["ada@example.org"],
                    "cc": [],
                    "bcc": [],
                    "reply_to": [],
                    "subject": "Re: Consulta de proyecto",
                    "message_id": "<msg-2@javierhenao.com>",
                    "html": "<p>Gracias, Ada.</p>",
                    "text": "Gracias, Ada.",
                    "attachments": [],
                    "read": True,
                    "received_at": "2026-12-29T16:00:00.000Z",
                },
            ]
        }
        self.drafts = {}
        self.calls = []
        self.sent = []
        self.sent_headers = {}
        self.sent_emails = {}
        self.forwarded = []
        self.forward_headers = {}
        self.updated_threads = []
        self.labels_set = []
        self._counter = 0

    def _next(self, prefix="draft"):
        self._counter += 1
        return f"{prefix}-{self._counter}"

    def list_threads(self, folder="inbox", label="", read=None, limit=30, after=None, before=None):
        self.calls.append(("list_threads", {"folder": folder, "label": label, "read": read, "limit": limit}))
        data = copy.deepcopy(self.threads)
        if folder:
            data = [t for t in data if t.get("folder") == folder]
        return {"object": "list", "data": data, "has_more": False}

    def search_threads(self, query="", folder="", label="", read=None, limit=30):
        self.calls.append(("search_threads", {"query": query, "folder": folder}))
        return {"object": "list", "data": copy.deepcopy(self.threads[:1]), "has_more": False}

    def list_labels(self):
        return {"object": "list", "data": copy.deepcopy(self.labels)}

    def create_label(self, name, color="#E39A4C"):
        label = {"id": self._next("lbl"), "name": name, "color": color}
        self.labels.append(label)
        return label

    def delete_label(self, label_id):
        self.labels = [label for label in self.labels if label["id"] != label_id]
        return {"ok": True}

    def get_thread(self, thread_id):
        for thread in self.threads:
            if thread["id"] == thread_id:
                return copy.deepcopy(thread)
        from .resend_client import ResendError

        raise ResendError("Hilo no encontrado", status=404)

    def update_thread(self, thread_id, **fields):
        self.updated_threads.append((thread_id, fields))
        for thread in self.threads:
            if thread["id"] == thread_id:
                thread.update(fields)
                if "read" in fields:
                    for email in self.emails.get(thread_id, []):
                        email["read"] = fields["read"]
                return copy.deepcopy(thread)
        return {}

    def set_thread_labels(self, thread_id, label_ids):
        self.labels_set.append((thread_id, list(label_ids)))
        return {"ok": True}

    def list_thread_emails(self, thread_id):
        return {"object": "list", "data": copy.deepcopy(self.emails.get(thread_id, []))}

    def get_thread_email(self, thread_id, email_id):
        for email in self.emails.get(thread_id, []):
            if email["id"] == email_id:
                return copy.deepcopy(email)
        from .resend_client import ResendError

        raise ResendError("Correo no encontrado", status=404)

    def create_draft(self, **kwargs):
        draft_id = self._next("draft")
        self.drafts[draft_id] = dict(kwargs)
        self.calls.append(("create_draft", kwargs))
        return {"id": draft_id}

    def update_draft(self, draft_id, **fields):
        self.calls.append(("update_draft", {"draft_id": draft_id, **fields}))
        self.drafts.setdefault(draft_id, {}).update(fields)
        return {"id": draft_id}

    def send_draft(self, draft_id, headers=None):
        draft = copy.deepcopy(self.drafts.get(draft_id, {}))
        email_id = self._next("email")
        self.sent.append((draft_id, draft))
        self.sent_headers[draft_id] = copy.deepcopy(headers or {})
        self.calls.append(("send_draft", {"draft_id": draft_id, "headers": headers}))
        self.sent_emails[email_id] = {
            "id": email_id,
            "message_id": f"<{email_id}@javierhenao.com>",
            "to": draft.get("to") or ["contacto@javierhenao.com"],
            "subject": draft.get("subject") or "(Sin asunto)",
            "last_event": "sent",
        }
        return {"id": email_id}

    def get_email(self, email_id):
        from .resend_client import ResendError

        if email_id not in self.sent_emails:
            raise ResendError("Correo no encontrado", status=404)
        return copy.deepcopy(self.sent_emails[email_id])

    def delete_draft(self, draft_id):
        self.drafts.pop(draft_id, None)
        return {"ok": True}

    def reply(self, thread_id, email_id, **kwargs):
        self.sent.append((f"reply:{thread_id}:{email_id}", kwargs))
        return {"id": self._next("email")}

    def forward(self, thread_id, email_id, **kwargs):
        new_id = self._next("email")
        headers = kwargs.pop("headers", None)
        self.forwarded.append({"thread_id": thread_id, "email_id": email_id, **kwargs})
        self.forward_headers[new_id] = copy.deepcopy(headers or {})
        self.sent_emails[new_id] = {
            "id": new_id,
            "message_id": f"<{new_id}@javierhenao.com>",
            "to": kwargs.get("to") or [],
            "subject": kwargs.get("subject") or "(Sin asunto)",
            "last_event": "sent",
        }
        return {"id": new_id}

    def metrics(self, *, start_date, end_date, timezone_name="UTC", metrics=("sent", "received")):
        return {"totals": {"sent": 3, "received": 5}}


def fake_unconfigured():
    fake = FakeResend()
    fake.configured = False
    return fake
