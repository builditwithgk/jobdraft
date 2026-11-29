import email
import imaplib
from email import policy

import pytest

from jobdraft import mail


class FakeIMAP:
    """Records every command. Any command not listed here is a test failure."""

    def __init__(self, folders=(b'(\\HasNoChildren \\Drafts) "/" "[Gmail]/Brouillons"',), password="abcdabcdabcdabcd"):
        self.folders, self.password, self.commands, self.appended = list(folders), password, [], []

    def login(self, user, password):
        self.commands.append("login")
        if password != self.password:
            raise imaplib.IMAP4.error("no")

    def list(self):
        self.commands.append("list")
        return "OK", self.folders

    def append(self, folder, flags, when, message):
        self.commands.append("append")
        self.appended.append((folder, flags, message))
        return "OK", [b""]

    def logout(self):
        self.commands.append("logout")

    def __getattr__(self, name):
        raise AssertionError(f"jobdraft must never call IMAP {name}()")


def drafts(box, password="abcd abcd abcd abcd"):
    return mail.GmailDrafts("sam@mail.example", password, factory=lambda *_: box)


def test_a_draft_uses_four_commands_and_the_localised_folder():
    box = FakeIMAP()
    assert drafts(box).add(b"Subject: x\r\n\r\ny") == "[Gmail]/Brouillons"
    assert box.commands == ["login", "list", "append", "logout"]
    assert box.appended[0][:2] == ('"[Gmail]/Brouillons"', "(\\Draft)")


def test_checking_writes_nothing():
    box = FakeIMAP()
    drafts(box).check()
    assert box.commands == ["login", "list", "logout"]


def test_wrong_password_is_explained_and_not_echoed():
    box = FakeIMAP()
    with pytest.raises(mail.MailError) as error:
        drafts(box, "wrongwrong").check()
    assert "wrongwrong" not in str(error.value) and box.commands[-1] == "logout"


def test_no_drafts_folder():
    with pytest.raises(mail.MailError):
        drafts(FakeIMAP(folders=[b'(\\HasNoChildren) "/" "INBOX"'])).check()


def test_message_carries_the_resume(tmp_path):
    resume = tmp_path / "resume.pdf"
    resume.write_bytes(b"%PDF-1.4 sample")
    raw = mail.build_message(
        subject="Data  Engineer\nrole", body="Hello — é", to="hr@x.example", sender="sam@mail.example",
        sender_name="Sam Rivera", reply_to="me@mail.example", attachment=resume,
        attachment_name="Sam-Rivera.pdf", unsent=True,
    )
    message = email.message_from_bytes(raw, policy=policy.default)
    assert message["Subject"] == "Data Engineer role" and message["X-Unsent"] == "1"
    assert message["From"] == "Sam Rivera <sam@mail.example>" and message["Reply-To"] == "me@mail.example"
    assert "é" in message.get_body().get_content()
    assert [p.get_filename() for p in message.iter_attachments()] == ["Sam-Rivera.pdf"]


@pytest.mark.parametrize(
    "bad", ["a@x.example, b@x.example", "x@y.example\nBcc: z@y.example", "Name <a@x.example>", "nobody"]
)
def test_only_one_plain_address(bad):
    with pytest.raises(mail.MailError):
        mail.build_message(subject="s", body="b", to=bad)
