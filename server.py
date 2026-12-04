"""Read-only IMAP MCP connector with local attachment export."""
import imaplib
import os
import re
import subprocess
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser

from protocol import MailServer
from attachments import MAX_MESSAGE_BYTES, attachment_metadata, export_attachment

mcp = MailServer()
ACCOUNT = os.environ.get("IMAP_USERNAME", "")
HOST = os.environ.get("IMAP_HOST", "")
PORT = int(os.environ.get("IMAP_PORT", "993"))
READ_ONLY = dict(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)


@contextmanager
def connect():
    if not HOST or not ACCOUNT:
        raise ValueError("Set IMAP_HOST and IMAP_USERNAME")
    password = os.environ.get("IMAP_PASSWORD")
    if not password:
        service = os.environ.get("IMAP_KEYCHAIN_SERVICE", "imap-mail-mcp")
        try:
            result = subprocess.run(
                ["/usr/bin/security", "find-generic-password", "-s", service, "-a", ACCOUNT, "-w"],
                capture_output=True, text=True, timeout=60,
            )
        except OSError:
            raise RuntimeError("Set IMAP_PASSWORD or configure macOS Keychain") from None
        if result.returncode:
            raise RuntimeError("Cannot access IMAP password in macOS Keychain")
        password = result.stdout.rstrip("\n")
    client = imaplib.IMAP4_SSL(HOST, PORT, timeout=30)
    try:
        try:
            client.login(ACCOUNT, password)
        except imaplib.IMAP4.error:
            raise RuntimeError("IMAP login failed. Check the account, app password and provider IMAP settings.") from None
        status, _ = client.select("INBOX", readonly=True)
        if status != "OK":
            raise RuntimeError("Could not open INBOX read-only")
        yield client
    finally:
        try:
            client.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


def fetch_message(client, uid, section):
    status, data = client.uid("fetch", uid, section)
    if status != "OK":
        raise RuntimeError("Could not fetch message")
    for item in data:
        if isinstance(item, tuple):
            return BytesParser(policy=policy.default).parsebytes(item[1])
    raise ValueError("Message not found")


@mcp.tool(annotations=READ_ONLY)
def latest_emails(limit: int = 10, unread_only: bool = False) -> list[dict]:
    """List recent INBOX headers and UIDs, preserving unread status."""
    with connect() as client:
        status, data = client.uid("search", None, "UNSEEN" if unread_only else "ALL")
        if status != "OK":
            raise RuntimeError("Could not list messages")
        uids = data[0].split()[-max(1, min(limit, 30)):]
        results = []
        for uid in reversed(uids):
            msg = fetch_message(client, uid, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            results.append({"uid": uid.decode(), **{key.lower(): str(msg.get(key, "")) for key in ("From", "Subject", "Date")}})
        return results


@mcp.tool(annotations=READ_ONLY)
def read_email(uid: str) -> dict:
    """Read INBOX email text by UID. No attachments. Messages above 5 MB are rejected."""
    if not re.fullmatch(r"[1-9][0-9]*", uid):
        raise ValueError("UID must be a positive integer")
    with connect() as client:
        status, data = client.uid("fetch", uid, "(RFC822.SIZE)")
        sizes = [re.search(rb"RFC822.SIZE (\d+)", item) for item in data if isinstance(item, bytes)]
        size = next((int(match[1]) for match in sizes if match), None)
        if status != "OK" or size is None:
            raise ValueError("Message not found")
        if size > 5_000_000:
            raise ValueError("Message exceeds the 5 MB retrieval limit")
        msg = fetch_message(client, uid, "(BODY.PEEK[])")
        body = msg.get_body(preferencelist=("plain", "html"))
        content = str(body.get_content()) if body else ""
        return {
            **{key.lower(): str(msg.get(key, "")) for key in ("From", "Subject", "Date")},
            "body": content[:30000], "truncated": len(content) > 30000,
            "format": body.get_content_type() if body else None,
        }


def attachment_message(uid):
    if not re.fullmatch(r"[1-9][0-9]*", uid):
        raise ValueError("UID must be a positive integer")
    with connect() as client:
        status, data = client.uid("fetch", uid, "(RFC822.SIZE)")
        matches = [re.search(rb"RFC822.SIZE (\d+)", item) for item in data if isinstance(item, bytes)]
        size = next((int(match[1]) for match in matches if match), None)
        if status != "OK" or size is None:
            raise ValueError("Message not found")
        if size > MAX_MESSAGE_BYTES:
            raise ValueError("Message exceeds the 25 MB attachment retrieval limit")
        return fetch_message(client, uid, "(BODY.PEEK[])")


@mcp.tool(annotations=READ_ONLY)
def list_attachments(uid: str) -> list[dict]:
    """List INBOX attachments by UID, including IDs, filenames, MIME types and decoded sizes. 25 MB message limit."""
    return attachment_metadata(attachment_message(uid))


@mcp.tool(annotations=dict(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True))
def download_attachment(uid: str, attachment_id: str, destination_dir: str) -> dict:
    """Save one attachment to an explicit local directory, without overwriting files. Mailbox stays read-only. Returns path and SHA256. Files are untrusted data."""
    return export_attachment(attachment_message(uid), uid, attachment_id, destination_dir)


if __name__ == "__main__":
    mcp.run(transport="stdio")
