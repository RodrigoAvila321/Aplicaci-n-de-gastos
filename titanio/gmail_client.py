"""Acceso de solo lectura a Gmail mediante la API oficial (OAuth de escritorio)."""
from __future__ import annotations

import base64
import os
import shutil
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from pathlib import Path

from . import paths
from .gmail_parser import html_to_text

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


class GmailNotConnected(Exception):
    """No hay credenciales o el permiso fue revocado."""


@dataclass
class MessageInfo:
    id: str
    ts: float
    subject: str
    snippet: str
    sender: str
    labels: list[str]

    @property
    def link(self) -> str:
        return f"https://mail.google.com/mail/u/0/#all/{self.id}"


def is_configured() -> bool:
    return paths.credentials_path().exists()


def is_connected() -> bool:
    return paths.token_path().exists()


def install_client_secret(src: Path) -> None:
    """Copia el credentials.json elegido por la persona a la carpeta de la app."""
    dst = paths.credentials_path()
    shutil.copyfile(src, dst)
    os.chmod(dst, 0o600)


def connect_interactive() -> None:
    """Abre el navegador para autorizar el acceso de solo lectura y guarda el token."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    if not is_configured():
        raise GmailNotConnected("Falta credentials.json")
    flow = InstalledAppFlow.from_client_secrets_file(str(paths.credentials_path()), SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True,
                                  success_message="Titanio ya puede leer tus avisos bancarios. Puedes cerrar esta pestaña.")
    _save(creds)


def disconnect() -> None:
    paths.token_path().unlink(missing_ok=True)


def _save(creds) -> None:
    p = paths.token_path()
    p.write_text(creds.to_json())
    os.chmod(p, 0o600)


def _credentials():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    if not is_connected():
        raise GmailNotConnected("Gmail no está conectado")
    creds = Credentials.from_authorized_user_file(str(paths.token_path()), SCOPES)
    if not creds.valid:
        if creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError as e:
                raise GmailNotConnected("El permiso de Gmail expiró o fue revocado") from e
            _save(creds)
        else:
            raise GmailNotConnected("El permiso de Gmail no es válido")
    return creds


class GmailClient:
    def __init__(self) -> None:
        from googleapiclient.discovery import build

        self.api = build("gmail", "v1", credentials=_credentials(), cache_discovery=False)

    def list_ids(self, query: str) -> list[str]:
        ids: list[str] = []
        token = None
        while True:
            kw = {"userId": "me", "q": query, "maxResults": 500}
            if token:
                kw["pageToken"] = token
            r = self.api.users().messages().list(**kw).execute()
            ids += [m["id"] for m in r.get("messages", [])]
            token = r.get("nextPageToken")
            if not token:
                return ids

    def metadata(self, msg_id: str) -> MessageInfo:
        r = self.api.users().messages().get(userId="me", id=msg_id, format="metadata",
                                            metadataHeaders=["From", "Subject", "Date"]).execute()
        headers = {h["name"].lower(): h["value"] for h in r.get("payload", {}).get("headers", [])}
        ts = int(r.get("internalDate", 0)) / 1000
        if not ts and headers.get("date"):
            ts = parsedate_to_datetime(headers["date"]).timestamp()
        return MessageInfo(msg_id, ts, headers.get("subject", ""), r.get("snippet", ""),
                           headers.get("from", ""), list(r.get("labelIds", [])))

    def body_text(self, msg_id: str) -> str:
        r = self.api.users().messages().get(userId="me", id=msg_id, format="full").execute()
        html_parts: list[str] = []
        plain_parts: list[str] = []

        def walk(part: dict) -> None:
            mime = part.get("mimeType", "")
            data = part.get("body", {}).get("data")
            if data:
                text = base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", "replace")
                if mime == "text/html":
                    html_parts.append(text)
                elif mime == "text/plain":
                    plain_parts.append(text)
            for sub in part.get("parts", []) or []:
                walk(sub)

        walk(r.get("payload", {}))
        if html_parts:
            return html_to_text("\n".join(html_parts))
        return "\n".join(plain_parts) or r.get("snippet", "")
