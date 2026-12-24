import os
import sys
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

if sys.platform != 'win32':
    raise unittest.SkipTest('Windows host UI')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt6.QtWidgets import QApplication
from clients.windows.host_app import RemoteAssistanceDialog
from remote_support.client import RelayClient
from remote_support.relay import RelayState, make_handler
from remote_support import windows_assistance


class WindowsAssistanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_waiting_room_connects_and_runs_without_dialog(self):
        server = ThreadingHTTPServer(('127.0.0.1', 0), make_handler(RelayState('support-token', 'Supporter')))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        address = f'http://127.0.0.1:{server.server_port}'
        supporter = RelayClient(address, supporter_token='support-token')
        dialog = RemoteAssistanceDialog(None)
        dialog.relay_url.setText(address)
        self.addCleanup(dialog.close)
        class LocalCommands:
            def close(self): pass
            def run_approved_command(self, command, cancel_event=None):
                return windows_assistance.run_approved_command(command, cancel_event=cancel_event)
        with patch('clients.windows.host_app.WinReachMcpClient', LocalCommands), patch('clients.windows.host_app.AssistanceGrantDialog', side_effect=AssertionError('Unexpected prompt')):
            dialog._start()
            def wait_for(callback, seconds=8):
                deadline = time.monotonic() + seconds
                while time.monotonic() < deadline:
                    self.app.processEvents()
                    value = callback()
                    if value: return value
                    time.sleep(0.03)
                self.fail('Timed out waiting for the assistance session')
            request = wait_for(lambda: next(iter(supporter.supporter_list_join_requests()), None))
            supporter.supporter_accept_join_request(request['device_id'])
            device = wait_for(lambda: next(iter(supporter.supporter_list_devices()), None))
            self.assertEqual(device['grants'], {'screen': True, 'commands': True, 'repair': True, 'control': True})
            action = supporter.supporter_run_command(device['device_id'], "Write-Output 'AGENTIC_OK'")
            result = wait_for(lambda: (lambda x: x.get('result') if x.get('status') == 'ready' else None)(supporter.supporter_get_assistance_result(action['request_id'])))
            self.assertIn('AGENTIC_OK', result['stdout'])
            dialog._disconnect()
            wait_for(lambda: not dialog.worker.isRunning())
