import tempfile
import unittest
from email.message import EmailMessage
from pathlib import Path
from attachments import attachment_metadata, export_attachment, safe_filename

class AttachmentsTest(unittest.TestCase):
    def message(self):
        message = EmailMessage()
        message.set_content('Body')
        message.add_attachment(b'%PDF-test', maintype='application', subtype='pdf', filename='../../замечания.pdf')
        return message

    def test_metadata_and_safe_export(self):
        message = self.message()
        self.assertEqual(attachment_metadata(message)[0]['filename'], 'замечания.pdf')
        with tempfile.TemporaryDirectory() as directory:
            result = export_attachment(message, '752', '1', directory)
            self.assertEqual(Path(result['path']).read_bytes(), b'%PDF-test')
            self.assertEqual(Path(result['path']).parent, Path(directory).resolve())
            with self.assertRaises(ValueError):
                export_attachment(message, '752', '1', directory)

    def test_invalid_ids_and_windows_paths(self):
        self.assertEqual(safe_filename('..\\..\\file.pdf'), 'file.pdf')
        with tempfile.TemporaryDirectory() as directory:
            for identifier in ('0', '../a', '99'):
                with self.assertRaises(ValueError):
                    export_attachment(self.message(), '752', identifier, directory)

    def test_attached_email_is_not_flattened(self):
        inner = self.message()
        outer = EmailMessage()
        outer.set_content('Forward')
        outer.add_attachment(inner, filename='forward.eml')
        rows = attachment_metadata(outer)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['content_type'], 'message/rfc822')

if __name__ == '__main__':
    unittest.main()
