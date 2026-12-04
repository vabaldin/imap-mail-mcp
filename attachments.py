"""MIME attachment extraction and safe local export (standard library only)."""
import hashlib
import re
from pathlib import Path

MAX_MESSAGE_BYTES = 25_000_000


def attachment_parts(message):
    def visit(part):
        if part.get_filename() is not None or part.get_content_disposition() == 'attachment':
            yield part
        elif part.is_multipart():
            for child in part.iter_parts():
                yield from visit(child)
    yield from visit(message)


def payload_bytes(part):
    if part.get_content_type() == 'message/rfc822':
        return b'\n'.join(item.as_bytes() for item in part.get_payload())
    return part.get_payload(decode=True) or b''


def safe_filename(name):
    name = re.split(r'[/\\]', name or '')[-1]
    name = re.sub(r'[\x00-\x1f\x7f:]', '_', name).strip(' .')
    return (name[:180] or 'attachment.bin')


def attachment_metadata(message):
    return [{'attachment_id': str(index), 'filename': safe_filename(part.get_filename()),
             'content_type': part.get_content_type(), 'size_bytes': len(payload_bytes(part))}
            for index, part in enumerate(attachment_parts(message), 1)]


def export_attachment(message, uid, attachment_id, directory):
    if not re.fullmatch(r'[1-9][0-9]*', attachment_id):
        raise ValueError('Attachment ID must be a positive integer from list_attachments')
    parts = list(attachment_parts(message))
    index = int(attachment_id) - 1
    if index >= len(parts):
        raise ValueError('Attachment not found')
    part = parts[index]
    content = payload_bytes(part)
    directory = Path(directory).expanduser().resolve()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f'{uid}_{attachment_id}_{safe_filename(part.get_filename())}'
    try:
        with path.open('xb') as output:
            output.write(content)
    except FileExistsError:
        raise ValueError('Destination already exists; choose another download directory') from None
    return {'path': str(path), 'size_bytes': len(content),
            'sha256': hashlib.sha256(content).hexdigest(), 'content_type': part.get_content_type()}
