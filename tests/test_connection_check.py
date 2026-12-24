import io
import json
import socket
import unittest
import urllib.error
from unittest.mock import patch

from remote_support.client import check_relay_connection


class ConnectionCheckTests(unittest.TestCase):
    def test_reachable_metadata(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def read(self, _limit): return json.dumps({'resource': 'https://relay.example/mcp', 'authorization_servers': ['https://auth.example']}).encode()
        with patch('remote_support.client.urllib.request.urlopen', return_value=Response()):
            result = check_relay_connection('https://relay.example')
        self.assertIn('Relay reachable', result)

    def test_dns_failure_reports_cause(self):
        with patch('remote_support.client.urllib.request.urlopen', side_effect=urllib.error.URLError(socket.gaierror(-2, 'failed'))):
            result = check_relay_connection('https://relay.example')
        self.assertIn('DNS', result)

    def test_rejects_credentials_before_network(self):
        with patch('remote_support.client.urllib.request.urlopen') as request:
            result = check_relay_connection('https://user:secret@relay.example')
        self.assertIn('remove credentials', result)
        self.assertNotIn('secret', result)
        request.assert_not_called()

    def test_unrecognized_server_does_not_claim_success(self):
        class Response:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def read(self, _limit): return b'<html>Captive portal</html>'
        with patch('remote_support.client.urllib.request.urlopen', return_value=Response()):
            result = check_relay_connection('https://relay.example')
        self.assertIn('not a recognized', result)
