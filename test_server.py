import unittest
from unittest.mock import patch, MagicMock
import server

class ServerTests(unittest.TestCase):
    def test_generic_connection_preserves_readonly(self):
        client = MagicMock()
        client.select.return_value = ('OK', [])
        with patch.object(server, 'HOST', 'imap.example.com'), patch.object(server, 'ACCOUNT', 'user@example.com'), patch.dict(server.os.environ, {'IMAP_PASSWORD': 'test-only'}), patch.object(server.imaplib, 'IMAP4_SSL', return_value=client) as factory:
            with server.connect():
                pass
        factory.assert_called_once_with('imap.example.com', 993, timeout=30)
        client.login.assert_called_once_with('user@example.com', 'test-only')
        client.select.assert_called_once_with('INBOX', readonly=True)
        client.logout.assert_called_once()

    def test_oversize_rejected_before_body_fetch(self):
        client = MagicMock()
        client.uid.return_value = ('OK', [b'1 (RFC822.SIZE 25000001)'])
        with patch.object(server, 'connect') as connection:
            connection.return_value.__enter__.return_value = client
            with self.assertRaises(ValueError):
                server.list_attachments('1')
        client.uid.assert_called_once_with('fetch', '1', '(RFC822.SIZE)')

    def test_protocol_discovery_and_invalid_uid(self):
        names = {tool['name'] for tool in server.mcp.describe()['tools']}
        self.assertEqual(names, {'latest_emails', 'read_email', 'list_attachments', 'download_attachment'})
        response = server.mcp.handle({'method': 'tools/call', 'params': {'name': 'list_attachments', 'arguments': {'uid': '1:*'}}})
        self.assertTrue(response['isError'])

if __name__ == '__main__':
    unittest.main()
