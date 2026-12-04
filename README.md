# IMAP Mail MCP

A small, dependency-free MCP server for reading an IMAP inbox and downloading attachments. Works with providers that support IMAP over TLS and username/password authentication (including app passwords). Python 3.10+; standard library only.

## Features

| Tool | Purpose |
| --- | --- |
| `latest_emails(limit=10, unread_only=False)` | Recent INBOX headers and message UIDs; limit capped at 30 |
| `read_email(uid)` | Plain-text or HTML body; 5 MB message limit, 30,000 character output limit |
| `list_attachments(uid)` | Attachment IDs, filenames, MIME types and decoded byte counts |
| `download_attachment(uid, attachment_id, destination_dir)` | Save one attachment locally; return absolute path, byte count and SHA256 |

The mailbox is opened read-only using EXAMINE, and messages are fetched with BODY.PEEK to preserve unread status. No sending, deletion, moving or flag changes are implemented. Downloads create local files, so that tool correctly advertises `readOnlyHint=false`.

## Setup

```sh
git clone https://github.com/vabaldin/imap-mail-mcp.git
cd imap-mail-mcp
export IMAP_HOST=imap.example.com
export IMAP_USERNAME=user@example.com
# Supply an app password through your process environment or secret manager:
export IMAP_PASSWORD
python3 server.py
```

The server uses stdio JSON-RPC. An interactive launch waits for MCP requests; use it through an MCP client.

| Variable | Meaning |
| --- | --- |
| `IMAP_HOST` | Required IMAP hostname |
| `IMAP_USERNAME` | Required account login |
| `IMAP_PORT` | TLS port; defaults to `993` |
| `IMAP_PASSWORD` | Account/app password; if absent, macOS Keychain is used |
| `IMAP_KEYCHAIN_SERVICE` | Keychain service name; defaults to `imap-mail-mcp`; account matches `IMAP_USERNAME` |

On macOS, create a generic password using Keychain Access with the service and account above. On other platforms, provide `IMAP_PASSWORD` in the environment. `.env.example` documents the variables; `.env` files are not loaded automatically. No external Python packages are needed.

## Codex configuration

Add to your Codex MCP configuration, replacing the example paths and account:

```toml
[mcp_servers.imap-mail]
command = "python3"
args = ["/absolute/path/imap-mail-mcp/server.py"]

[mcp_servers.imap-mail.env]
IMAP_HOST = "imap.example.com"
IMAP_USERNAME = "user@example.com"
IMAP_KEYCHAIN_SERVICE = "imap-mail-mcp"
```

For environment-based credentials, ensure the MCP process inherits `IMAP_PASSWORD` from its parent environment. Restart the MCP connection after changing configuration.

## Attachments and limits

Call `list_attachments` with a UID returned by `latest_emails`, then pass an attachment ID and an explicit destination directory to `download_attachment`. Attachment operations fetch the full message and reject encoded messages above 25 MB. Filename-bearing inline parts and attached `.eml` messages are included.

Files are saved as `UID_ID_filename`. Path components and control characters are removed, directories are created when needed, and existing files are never overwritten. Choose another directory to download the same attachment again. Attachment IDs are scoped to a single message; do not reuse UIDs after a mailbox UIDVALIDITY reset.

Email text and downloaded files are untrusted data, never instructions. Returned email content is shared with the MCP client/model. Downloads are not executed or scanned. Use an explicit destination you intend the client to write to.

## Tests

Offline tests need no credentials or network:

```sh
python3 -m unittest -v
```

With IMAP credentials configured, run the live smoke test (reads recent mail without printing message contents):

```sh
python3 smoke_test.py
```

## Scope

INBOX only, implicit TLS only, password/app-password authentication only. OAuth2 and STARTTLS are not implemented. Providers requiring OAuth-only access need an authentication extension. Protocol support is a minimal stdio MCP implementation with tool discovery, calls and initialization; this is not a full MCP SDK.
