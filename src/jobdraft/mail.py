"""Handing the letter over: a Gmail draft or an email file. Nothing is ever sent.

There is no sending code in this project. The mailbox is used for exactly four
things: sign in, list the folders to find Drafts, add one draft, sign out. No
mailbox is ever opened and no message is ever read. Tests enforce both.
"""

from __future__ import annotations

import imaplib
import mimetypes
import re
import ssl
import time
from collections.abc import Callable
from email.headerregistry import Address
from email.message import EmailMessage
from email.policy import SMTP
from pathlib import Path
from typing import Any

_LIST_LINE = re.compile(r'^\((?P<flags>[^)]*)\)\s+(?:"[^"]*"|NIL)\s+(?P<name>.+)$')
_ADDRESS = re.compile(r"^[^@\s,;<>\"()]+@[^@\s,;<>\"()]+\.[^@\s,;<>\"()]+$")


class MailError(RuntimeError):
    """The message is shown to the user as it is."""


def clean_address(value: str, label: str) -> str:
    """One plain email address, or empty. Anything else is refused."""
    value = (value or "").strip()
    if value and not _ADDRESS.match(value):
        raise MailError(f"The {label} address is not a single, plain email address.")
    return value


def build_message(
    *, subject: str, body: str, to: str = "", sender: str = "", sender_name: str = "",
    reply_to: str = "", attachment: Path | None = None, attachment_name: str = "",
    unsent: bool = False,
) -> bytes:
    message = EmailMessage()
    sender = clean_address(sender, "sender")
    to = clean_address(to, "To")
    reply_to = clean_address(reply_to, "reply-to")
    if sender:
        local, _, domain = sender.rpartition("@")
        message["From"] = Address(" ".join(sender_name.split()), local, domain)
    if to:
        message["To"] = to
    if reply_to:
        message["Reply-To"] = reply_to
    message["Subject"] = " ".join(subject.split())
    if unsent:
        message["X-Unsent"] = "1"  # some desktop mail programs open this as a draft
    message.set_content(body.replace("\r\n", "\n"))
    if attachment is not None:
        guessed, _ = mimetypes.guess_type(attachment.name)
        maintype, _, subtype = (guessed or "application/octet-stream").partition("/")
        message.add_attachment(
            attachment.read_bytes(), maintype=maintype, subtype=subtype,
            filename=attachment_name or attachment.name,
        )
    return message.as_bytes(policy=SMTP)


class GmailDrafts:
    """The only mailbox access in the project."""

    def __init__(
        self, address: str, password: str, host: str = "imap.gmail.com", port: int = 993,
        factory: Callable[..., Any] | None = None,
    ):
        if not address or not password:
            raise MailError("Enter your Gmail address and app password in Settings.")
        self.address = address
        # Google shows app passwords in groups of four with spaces.
        self._password = "".join(password.split())
        self.host, self.port = host, port
        self._factory = factory or (
            lambda h, p: imaplib.IMAP4_SSL(h, p, ssl_context=ssl.create_default_context(), timeout=30)
        )

    def _run(self, action: Callable[[Any, str], Any]) -> Any:
        try:
            box = self._factory(self.host, self.port)
        except (OSError, imaplib.IMAP4.error) as exc:
            raise MailError(f"Could not connect to {self.host}:{self.port}.") from exc
        try:
            try:
                box.login(self.address, self._password)
            except (imaplib.IMAP4.error, UnicodeError) as exc:
                raise MailError(
                    "Sign-in was refused. Use an app password (not your normal password), "
                    "check that 2-Step Verification is on, and note that company Workspace "
                    "accounts usually cannot use app passwords."
                ) from exc
            return action(box, self._drafts_folder(box))
        except (OSError, imaplib.IMAP4.error) as exc:
            raise MailError("The mail server stopped responding. Try again.") from exc
        finally:
            try:
                box.logout()
            except (OSError, imaplib.IMAP4.error):
                pass

    @staticmethod
    def _drafts_folder(box: Any) -> str:
        """The folder the server marks `\\Drafts`, so localised names work."""
        status, lines = box.list()
        if status == "OK":
            for line in lines or []:
                if isinstance(line, bytes):
                    match = _LIST_LINE.match(line.decode("utf-8", "replace"))
                    if match and "\\drafts" in match["flags"].lower().split():
                        return match["name"].strip().strip('"')
        raise MailError(
            "The server did not say which folder holds drafts. For Gmail, enable "
            "'Show in IMAP' for Drafts in Gmail's label settings."
        )

    def check(self) -> str:
        """Sign in and find Drafts. Writes nothing."""
        return self._run(lambda _box, folder: folder)

    def add(self, message: bytes) -> str:
        """Add one draft. Returns the folder it went to."""

        def action(box: Any, folder: str) -> str:
            quoted = '"' + folder.replace("\\", "\\\\").replace('"', '\\"') + '"'
            status, _ = box.append(quoted, "(\\Draft)", imaplib.Time2Internaldate(time.time()), message)
            if status != "OK":
                raise MailError("The server did not accept the draft.")
            return folder

        return self._run(action)
