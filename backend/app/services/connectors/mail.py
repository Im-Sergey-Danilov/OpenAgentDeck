"""
Email connector over IMAP/SMTP (works with Open-Xchange, Dovecot, Exchange, ...): search, read, send, and memory sync.
"""
import asyncio
import email
import email.policy
import imaplib
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import getaddresses, parsedate_to_datetime
from urllib.parse import urlparse

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.documents.reader import document_reader
from app.services.memory.source import MemoryItem, MemorySource


class MailConnector(Connector, MemorySource):
    kind = "mail"
    title = "Email (IMAP/SMTP)"
    description = "Read, search and send email; e.g. Open-Xchange App Suite mailboxes. Feeds the memory engine."
    base_url_help = "IMAP URL, e.g. imaps://mail.example.com:993"
    option_fields = [
        Field("smtp_url", "SMTP URL", help="smtps://mail.example.com:465 or smtp://mail.example.com:587 (STARTTLS)"),
        Field("sent_folder", "Sent folder", required=False, default="Sent"),
    ]
    credential_fields = [
        Field("username", "Mail login"),
        Field("password", "Password or app password", secret=True),
        Field("from_address", "From address", required=False, help="Defaults to the login"),
    ]
    first_sync_days = 30

    def _imap(self) -> imaplib.IMAP4:
        url = urlparse(self.base_url if "://" in self.base_url else f"imaps://{self.base_url}")
        if url.scheme == "imaps":
            client = imaplib.IMAP4_SSL(url.hostname, url.port or 993, timeout=30)
        else:
            client = imaplib.IMAP4(url.hostname, url.port or 143, timeout=30)
            if "STARTTLS" in client.capabilities:
                client.starttls()
        client.login(self.credentials.get("username", ""), self.credentials.get("password", ""))
        return client

    async def _run(self, fn, *args):
        try:
            return await asyncio.to_thread(fn, *args)
        except (imaplib.IMAP4.error, smtplib.SMTPException, OSError) as exc:
            raise ConnectorError(f"Mail server error: {exc}") from exc

    @staticmethod
    def _parse(raw: bytes) -> EmailMessage:
        return email.message_from_bytes(raw, policy=email.policy.default)

    @staticmethod
    def _body(message: EmailMessage) -> str:
        part = message.get_body(preferencelist=("plain", "html"))
        if not part:
            return ""
        content = part.get_content()
        return document_reader._html(content) if part.get_content_type() == "text/html" else content

    @staticmethod
    def _date(message: EmailMessage) -> datetime:
        try:
            value = parsedate_to_datetime(message.get("Date"))
            return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            return datetime.now(timezone.utc)

    def _summary(self, uid: str, message: EmailMessage) -> str:
        return (f"uid {uid} | {self._date(message):%Y-%m-%d %H:%M} | from {message.get('From', '')} | "
                f"{message.get('Subject', '')}")

    def _search_sync(self, criteria: str, folder: str, limit: int) -> str:
        client = self._imap()
        try:
            client.select(f'"{folder}"', readonly=True)
            _, data = client.uid("SEARCH", "CHARSET", "UTF-8", criteria) if not criteria.isascii() \
                else client.uid("SEARCH", None, criteria)
            uids = data[0].split()[-limit:][::-1]
            lines = []
            for uid in uids:
                _, fetched = client.uid("FETCH", uid, "(BODY.PEEK[HEADER])")
                lines.append(self._summary(uid.decode(), self._parse(fetched[0][1])))
            return "\n".join(lines) or "No messages."
        finally:
            client.logout()

    def _read_sync(self, uid: str, folder: str) -> str:
        client = self._imap()
        try:
            client.select(f'"{folder}"', readonly=True)
            _, fetched = client.uid("FETCH", uid, "(BODY.PEEK[])")
            if not fetched or fetched[0] is None:
                return "Message not found."
            message = self._parse(fetched[0][1])
            attachments = [p.get_filename() for p in message.iter_attachments() if p.get_filename()]
            headers = "\n".join(f"{h}: {message.get(h, '')}" for h in ("From", "To", "Cc", "Date", "Subject"))
            extra = f"\nAttachments: {', '.join(attachments)}" if attachments else ""
            return f"{headers}{extra}\n\n{self._body(message)[:30000]}"
        finally:
            client.logout()

    def _send_sync(self, to: str, subject: str, body: str, cc: str) -> str:
        url = urlparse(self.options.get("smtp_url", ""))
        if not url.hostname:
            raise ConnectorError("The administrator has not configured an SMTP URL")
        sender = self.credentials.get("from_address") or self.credentials.get("username", "")
        message = EmailMessage()
        message["From"], message["To"], message["Subject"] = sender, to, subject
        if cc:
            message["Cc"] = cc
        message.set_content(body)
        smtp = smtplib.SMTP_SSL(url.hostname, url.port or 465, timeout=30) if url.scheme == "smtps" \
            else smtplib.SMTP(url.hostname, url.port or 587, timeout=30)
        try:
            smtp.ehlo()
            if url.scheme != "smtps" and smtp.has_extn("starttls"):
                smtp.starttls()
            if smtp.has_extn("auth"):
                smtp.login(self.credentials.get("username", ""), self.credentials.get("password", ""))
            smtp.send_message(message)
        finally:
            smtp.quit()
        try:
            client = self._imap()
            client.append(f'"{self.options.get("sent_folder") or "Sent"}"', "\\Seen", None, message.as_bytes())
            client.logout()
        except Exception:
            pass
        return f"Sent to {to}."

    def _memory_sync(self, cursor: str) -> tuple[list[MemoryItem], str]:
        client = self._imap()
        try:
            _, data = client.select("INBOX", readonly=True)
            validity = client.untagged_responses.get("UIDVALIDITY", [b"0"])[0].decode()
            last_validity, _, last_uid = cursor.partition(":")
            if cursor and last_validity == validity:
                _, found = client.uid("SEARCH", None, f"UID {int(last_uid) + 1}:*")
                uids = [u for u in found[0].split() if int(u) > int(last_uid)]
            else:
                since = (datetime.now(timezone.utc) - timedelta(days=self.first_sync_days)).strftime("%d-%b-%Y")
                _, found = client.uid("SEARCH", None, f"SINCE {since}")
                uids = found[0].split()
            uids = uids[-500:]
            items = []
            for uid in uids:
                _, fetched = client.uid("FETCH", uid, "(BODY.PEEK[])")
                if not fetched or fetched[0] is None:
                    continue
                message = self._parse(fetched[0][1])
                recipients = ", ".join(f"{n} <{a}>".strip() for n, a in getaddresses(
                    message.get_all("To", []) + message.get_all("Cc", [])))
                attachments = [p.get_filename() for p in message.iter_attachments() if p.get_filename()]
                items.append(MemoryItem(
                    kind="email", external_id=message.get("Message-ID") or f"{validity}:{uid.decode()}",
                    occurred_at=self._date(message), sender=str(message.get("From", "")), recipients=recipients,
                    subject=str(message.get("Subject", "")), body=self._body(message)[:8000], location="INBOX",
                    meta={"uid": uid.decode(), "attachments": attachments},
                ))
            new_cursor = f"{validity}:{uids[-1].decode()}" if uids else (cursor if last_validity == validity else f"{validity}:0")
            return items, new_cursor
        finally:
            client.logout()

    async def verify(self) -> str:
        await self._run(lambda: self._imap().logout())
        return self.credentials.get("username", "")

    async def fetch_memory(self, cursor: str) -> tuple[list[MemoryItem], str]:
        return await self._run(self._memory_sync, cursor)

    async def search(self, args: dict) -> str:
        terms = []
        for key, imap_key in (("from", "FROM"), ("subject", "SUBJECT"), ("text", "TEXT")):
            if args.get(key):
                terms.append(f'{imap_key} "{args[key]}"')
        if args.get("since"):
            terms.append(f"SINCE {datetime.fromisoformat(args['since']):%d-%b-%Y}")
        if args.get("unseen"):
            terms.append("UNSEEN")
        return await self._run(self._search_sync, " ".join(terms) or "ALL", args.get("folder") or "INBOX",
                               min(int(args.get("limit") or 20), 100))

    async def read(self, args: dict) -> str:
        return await self._run(self._read_sync, str(args["uid"]), args.get("folder") or "INBOX")

    async def send(self, args: dict) -> str:
        return await self._run(self._send_sync, args["to"], args["subject"], args["body"], args.get("cc", ""))

    def tools(self) -> list[Tool]:
        return [
            self.tool("search_mail", "Search a mail folder (default INBOX). Returns uid, date, sender, subject.",
                      schema({"from": {"type": "string"}, "subject": {"type": "string"}, "text": {"type": "string"},
                              "since": {"type": "string", "description": "ISO date"}, "unseen": {"type": "boolean"},
                              "folder": {"type": "string"}, "limit": {"type": "integer"}}), self.search),
            self.tool("read_mail", "Read one email by uid.",
                      schema({"uid": {"type": "string"}, "folder": {"type": "string"}}, ["uid"]), self.read),
            self.tool("send_mail", "Send an email from the user's mailbox.",
                      schema({"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"},
                              "cc": {"type": "string"}}, ["to", "subject", "body"]), self.send, writes=True),
        ]
