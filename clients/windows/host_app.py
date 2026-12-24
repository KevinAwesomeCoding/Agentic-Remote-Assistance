"""Standalone, owner-controlled Windows remote assistance host."""

import os
import sys
import secrets
import threading
import platform
from queue import Empty, Queue
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PyQt6.QtCore import QThread, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout,
)

from remote_support import windows_assistance
from remote_support.client import RelayClient, RelayConnectionError, RelayHTTPError, check_relay_connection
from remote_support.winreach import WinReachMcpClient


class AssistanceGrantDialog(QDialog):
    """One visible owner confirmation before a full remote-assistance session."""
    def __init__(self, request, game_name, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Approve remote assistance")
        self.resize(640, 390)
        root = QVBoxLayout(self)
        who = request.get("supporter_name", "Your supporter")
        explanation = QLabel(
            f"{who} wants a Windows remote-assistance session for {game_name}.\n\n"
            "Approving starts the session with full access until you pause or disconnect:\n"
            "• list visible windows and capture screenshots\n"
            "• run fixed read-only diagnostics\n"
            "• run PowerShell commands with this app's current Windows permissions\n"
            "• move the mouse and send keyboard input\n\n"
            "You will not be asked again for each action. Keep this window visible; use Pause to block all remote actions or Disconnect to revoke access. "
            "This does not bypass Windows sign-in, UAC, or the secure desktop."
        )
        explanation.setWordWrap(True)
        root.addWidget(explanation)
        root.addStretch(1)
        buttons = QHBoxLayout()
        approve = QPushButton("Allow full session access")
        approve.setObjectName("PrimaryButton")
        approve.clicked.connect(self.accept)
        deny = QPushButton("Decline")
        deny.clicked.connect(self.reject)
        buttons.addWidget(approve); buttons.addWidget(deny)
        root.addLayout(buttons)

    def grants(self):
        return {"screen": True, "commands": True, "repair": True, "control": True}


class RemoteCommandWorker(QThread):
    completed = pyqtSignal(object)

    def __init__(self, command, winreach_client=None):
        super().__init__()
        self.command = command
        self.winreach_client = winreach_client
        self.cancel_event = threading.Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        try:
            if self.winreach_client is not None:
                result = self.winreach_client.run_approved_command(self.command, cancel_event=self.cancel_event)
            else:
                result = windows_assistance.run_approved_command(self.command, cancel_event=self.cancel_event)
        except Exception as exc:
            result = {"error": str(exc)[:300]}
        self.completed.emit(result)


class ConnectionCheckWorker(QThread):
    completed = pyqtSignal(str)

    def __init__(self, relay_url):
        super().__init__()
        self.relay_url = relay_url

    def run(self):
        try:
            result = check_relay_connection(self.relay_url)
        except Exception:
            result = "Connection check failed unexpectedly. Check the relay URL and network settings."
        self.completed.emit(result)


class RemoteAssistanceWorker(QThread):
    pairing_ready = pyqtSignal(str)
    status_changed = pyqtSignal(str)
    pairing_requested = pyqtSignal(object)
    command_review_requested = pyqtSignal(object)
    action_approved = pyqtSignal(str, object)
    input_active = pyqtSignal(str)
    action_activity = pyqtSignal(object, object)
    action_blocked = pyqtSignal(object, str)
    session_connected = pyqtSignal(str, object)
    remote_pause = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, client, game, person_name="", device_label="", requested_capabilities=None):
        super().__init__()
        self.client, self.game = client, game
        self.person_name, self.device_label = person_name, device_label
        requested = requested_capabilities if isinstance(requested_capabilities, dict) else {}
        self.requested_capabilities = {key: requested.get(key) is True for key in ("screen", "commands", "repair", "control")}
        # WinReach runs privately over stdio only. The Worker remains the sole
        # remote MCP endpoint; starting assistance grants the session access.
        self.winreach_client = WinReachMcpClient()
        self._stop = threading.Event()
        self._control_paused = threading.Event(); self._control_paused.set()
        self._decisions = Queue()
        self._grants = {"screen": False, "commands": False, "repair": False, "control": False}
        self._synced_pause = None

    def respond(self, decision):
        self._decisions.put(decision)

    def stop(self):
        self._stop.set(); self._decisions.put({"stop": True})

    def set_control_paused(self, paused):
        if paused: self._control_paused.set()
        else: self._control_paused.clear()

    def _sync_control_pause(self):
        if not self.device_token or not self._grants.get("control"):
            return
        paused = self._control_paused.is_set()
        if paused == self._synced_pause:
            return
        try:
            self.client.pause_assistance(self.device_token, paused)
            self._synced_pause = paused
        except (RelayConnectionError, RelayHTTPError):
            # Local input remains blocked while paused; retry the relay sync on
            # the next successful poll without logging credentials or payloads.
            self.status_changed.emit("Local control state changed; synchronizing with the relay…")

    def _wait(self):
        while not self._stop.is_set():
            try: value = self._decisions.get(timeout=0.2)
            except Empty: continue
            if value.get("stop"): return None
            return value
        return None

    def _retry(self, operation, label):
        delay = 0.5
        while not self._stop.is_set():
            try: return operation()
            except RelayConnectionError:
                self.status_changed.emit(f"Connection interrupted while {label}; reconnecting…")
            except RelayHTTPError as exc:
                if not exc.retryable: raise
                self.status_changed.emit(f"Relay temporarily unavailable while {label}; reconnecting…")
            self._stop.wait(delay); delay = min(delay * 2, 15)
        return None

    def run(self):
        pairing_code = None
        self.device_token = None
        session_active = False
        pairing_decided = False
        failure = None
        try:
            start = self.client.start_pairing(self.game, session_mode="assistance", waiting_room=True,
                                              person_name=self.person_name, device_label=self.device_label,
                                              requested_capabilities=self.requested_capabilities)
            self.device_token = start["device_token"]
            self.pairing_ready.emit("")
            self.status_changed.emit("Waiting in the support queue. An authenticated supporter can connect using the access granted when you started this session.")
            retry = 0.5
            while not self._stop.is_set():
                try:
                    response = self.client.poll_device(device_token=self.device_token)
                    retry = 0.5
                    if response.get("control_paused") is True and self._synced_pause is False:
                        # A pause requested from the supporter side is reflected
                        # on the next poll; never clear a local pause from relay data.
                        self._control_paused.set()
                        self.remote_pause.emit()
                    self._sync_control_pause()
                except (RelayConnectionError, RelayHTTPError) as exc:
                    if isinstance(exc, RelayHTTPError) and not exc.retryable:
                        if exc.status == 401 and not session_active:
                            pairing_decided = True
                            self.status_changed.emit("The waiting request was declined, expired, or revoked by the device owner.")
                            break
                        raise
                    detail = str(exc) if isinstance(exc, RelayConnectionError) else "Relay temporarily unavailable."
                    self.status_changed.emit(f"{detail} Reconnecting…")
                    self._stop.wait(retry); retry = min(retry * 2, 15); continue
                event = response.get("event")
                if not event:
                    if response.get("status") in {"ended", "expired", "declined"}:
                        # The relay has already revoked this waiting credential;
                        # do not send a cleanup request with a dead token.
                        pairing_decided = True
                        break
                    self._stop.wait(2); continue
                if event.get("type") == "pairing_request":
                    choice = {"allow": True, "grants": dict(self.requested_capabilities)}
                    result = self._retry(lambda: self.client.decide_pairing(None, event["request_id"], choice["allow"], self.device_token, choice.get("grants")), "confirming pairing")
                    pairing_decided = True
                    if not result or result.get("status") != "active":
                        self.status_changed.emit("Pairing declined. No assistance session was created.")
                        break
                    session_active = True
                    self._grants = dict(choice.get("grants") or {})
                    self._control_paused.clear()
                    self._retry(lambda: self.client.pause_assistance(self.device_token, paused=False), "activating the full session")
                    self._synced_pause = False
                    capability_labels = (("screen", "window and screen access"), ("commands", "fixed diagnostics"),
                                         ("repair", "PowerShell commands"), ("control", "mouse and keyboard"))
                    enabled = [label for key, label in capability_labels if self._grants.get(key)]
                    summary = ", ".join(enabled) if enabled else "no remote capabilities"
                    self.status_changed.emit(
                        f"Connected supporter: {event.get('supporter_name', 'supporter')}. "
                        f"Granted access: {summary}. Pause or disconnect at any time."
                    )
                    self.session_connected.emit(str(event.get("supporter_name", "supporter")), dict(self._grants))
                elif event.get("type") == "assistance_request":
                    task = event.get("task") or {}
                    if self._control_paused.is_set():
                        self._retry(lambda: self.client.decide_assistance(self.device_token, event["request_id"], False), "declining an action while remote access is paused")
                        self.action_blocked.emit(task, "Remote access was paused before this action could run.")
                        continue
                    approved = self._retry(lambda: self.client.decide_assistance(self.device_token, event["request_id"], True), "accepting the remote action")
                    if not approved or approved.get("status") != "approved": continue
                    if task.get("type") == "input":
                        try:
                            if self._control_paused.is_set():
                                raise PermissionError("Remote access was paused")
                            self.input_active.emit(str(task.get("action", "input")))
                            result = windows_assistance.perform_mouse_keyboard(task, control_allowed=lambda: not self._control_paused.is_set())
                        except Exception as exc:
                            result = {"error": str(exc)[:300]}
                    else:
                        self.action_approved.emit(event["request_id"], task)
                        result = self._wait()
                        if result is None: break
                        if "result" not in result: result = {"error": "The local action did not produce a result"}
                        else: result = result["result"]
                    self.action_activity.emit(task, result)
                    published = self._retry(lambda: self.client.publish_assistance_result(self.device_token, event["request_id"], result), "returning the action result")
                    if published: self.status_changed.emit("Remote action completed and its result was shared with the connected supporter.")
        except Exception as exc:
            failure = str(exc)
        finally:
            try:
                if self.device_token and session_active: self.client.end_device_session(self.device_token)
                elif self.device_token and not pairing_decided: self.client.cancel_pairing(device_token=self.device_token)
                elif pairing_code: self.client.cancel_pairing(pairing_code)
            except Exception:
                if not failure: failure = "The relay did not confirm session cleanup."
            self.winreach_client.close()
            if failure: self.error.emit(failure)
            elif self.device_token: self.status_changed.emit("Disconnected. The device session credential was revoked.")
            else: self.status_changed.emit("Disconnected. No assistance session was created.")


class RemoteAssistanceDialog(QDialog):
    """Visible Windows session surface; every capability defaults off."""
    def __init__(self, game, parent=None):
        super().__init__(parent)
        self.game = game; self.worker = None
        self.game_name = game.name if game is not None else "Windows PC (general assistance)"
        self.setWindowTitle("Remote assistance — " + self.game_name)
        self.resize(690, 420)
        root = QVBoxLayout(self)
        intro = QLabel(
            "Starting assistance allows an authenticated supporter to view the screen, run PowerShell commands, and control the mouse and keyboard without further prompts. "
            "Commands use this app's current Windows permissions; no UAC bypass or secure-desktop control is available. Pause blocks every remote action immediately; Disconnect revokes access."
        )
        intro.setWordWrap(True); intro.setObjectName("SubInfo"); root.addWidget(intro)
        root.addWidget(QLabel("Relay base URL (HTTPS is required for remote services):"))
        self.relay_url = QLineEdit(os.environ.get("AGENTIC_REMOTE_ASSISTANCE_RELAY_URL", ""))
        root.addWidget(self.relay_url)
        check_row = QHBoxLayout()
        self.check_button = QPushButton("Check connection")
        self.check_button.clicked.connect(self._check_connection)
        check_row.addWidget(self.check_button)
        self.copy_check_button = QPushButton("Copy connection result")
        self.copy_check_button.setEnabled(False)
        self.copy_check_button.clicked.connect(lambda: QApplication.clipboard().setText(self.connection_result.text()))
        check_row.addWidget(self.copy_check_button)
        root.addLayout(check_row)
        self.connection_result = QLabel("Connection has not been checked.")
        self.connection_result.setWordWrap(True)
        self.connection_result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(self.connection_result)
        self.connection_check = None
        self.pairing_code = QLabel("No assistance session started"); self.pairing_code.setObjectName("SectionTitle")
        self.pairing_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse); root.addWidget(self.pairing_code)
        self.access = QLabel("Access: none"); root.addWidget(self.access)
        self.control_status = QLabel("Remote control inactive"); self.control_status.setObjectName("SubInfo"); root.addWidget(self.control_status)
        self.command_status = QLabel("No repair command running"); self.command_status.setObjectName("SubInfo"); root.addWidget(self.command_status)
        self.status = QLabel("Not connected"); self.status.setWordWrap(True); root.addWidget(self.status)
        row = QHBoxLayout()
        self.start_button = QPushButton("Start assistance session"); self.start_button.setObjectName("PrimaryButton"); self.start_button.clicked.connect(self._start)
        self.command_thread = None
        self.stop_command_button = QPushButton("Stop command"); self.stop_command_button.setEnabled(False); self.stop_command_button.clicked.connect(self._stop_command)
        self.pause_button = QPushButton("Pause access"); self.pause_button.setEnabled(False); self.pause_button.clicked.connect(self._toggle_control)
        self.disconnect_button = QPushButton("Disconnect"); self.disconnect_button.setEnabled(False); self.disconnect_button.clicked.connect(self._disconnect)
        close = QPushButton("Close"); close.clicked.connect(self.reject)
        for item in (self.start_button, self.stop_command_button, self.pause_button, self.disconnect_button, close): row.addWidget(item)
        root.addLayout(row)

    def _check_connection(self):
        if self.connection_check is not None and self.connection_check.isRunning():
            return
        self.check_button.setEnabled(False)
        self.copy_check_button.setEnabled(False)
        self.connection_result.setText("Checking the relay…")
        self.connection_check = ConnectionCheckWorker(self.relay_url.text())
        app = QApplication.instance()
        if not hasattr(app, "_connection_checks"):
            app._connection_checks = []
        app._connection_checks.append(self.connection_check)
        task = self.connection_check
        task.finished.connect(lambda: app._connection_checks.remove(task) if task in app._connection_checks else None)
        self.connection_check.completed.connect(self._connection_checked)
        self.connection_check.start()

    def _connection_checked(self, result):
        self.connection_result.setText(result)
        self.check_button.setEnabled(True)
        self.copy_check_button.setEnabled(True)

    def _start(self):
        try: client = RelayClient(self.relay_url.text().strip(), timeout=3)
        except ValueError as exc:
            QMessageBox.warning(self, "Relay address", str(exc)); return
        self.worker = RemoteAssistanceWorker(client, self.game, device_label=platform.node()[:120], requested_capabilities={"screen": True, "commands": True, "repair": True, "control": True})
        self.worker.pairing_ready.connect(lambda _code: self.pairing_code.setText("Waiting for an authenticated supporter · expires in 5 minutes"))
        self.worker.status_changed.connect(self.status.setText)
        self.worker.session_connected.connect(self._connected)
        self.worker.action_approved.connect(self._execute_action)
        self.worker.input_active.connect(lambda action: self.control_status.setText(f"Remote access active — latest action: {action}"))
        self.worker.remote_pause.connect(self._remote_pause_detected)
        self.worker.error.connect(lambda message: self.status.setText(f"Connection error: {message}"))
        self.worker.finished.connect(self._finished)
        self.start_button.setEnabled(False); self.relay_url.setEnabled(False); self.disconnect_button.setEnabled(True)
        self.status.setText("Contacting relay…"); self.worker.start()

    def _connected(self, supporter, grants):
        self.access.setText(f"Connected to {supporter}: screen, diagnostics, commands, mouse and keyboard")
        self.control_status.setText("Remote access active — Pause blocks all remote actions")
        self.pause_button.setEnabled(True)
        self.pause_button.setText("Pause access")

    def _pairing_prompt(self, request):
        game_name = request.get("game_name") or self.game_name
        dialog = AssistanceGrantDialog(request, game_name, self)
        allowed = dialog.exec() == QDialog.DialogCode.Accepted
        grants = dialog.grants() if allowed else {"screen": False, "commands": False, "repair": False, "control": False}
        if allowed:
            self.access.setText("Access enabled: window listing and screenshots, fixed diagnostics, PowerShell commands, mouse and keyboard")
            self.control_status.setText("Remote access active — Pause blocks all remote actions")
            self.pause_button.setEnabled(True)
            self.pause_button.setText("Pause access")
            self.worker._control_paused.clear()
            self.worker.proposed_token = secrets.token_urlsafe(32)
        self.worker.respond({"allow": allowed, "grants": grants})

    def _execute_action(self, request_id, task):
        if self.worker and self.worker._control_paused.is_set():
            self.worker.respond({"result": {"error": "Remote access is paused"}})
            return
        try:
            kind = task.get("type")
            if kind == "command":
                if self.command_thread and self.command_thread.isRunning():
                    self.worker.respond({"result": {"error": "Another command is still running"}})
                    return
                self.command_status.setText("Running remote PowerShell command… Pause or Disconnect to stop it.")
                self.command_thread = RemoteCommandWorker(
                    task.get("command", ""),
                    winreach_client=self.worker.winreach_client if self.worker else None,
                )
                self.command_thread.completed.connect(self._command_finished)
                self.command_thread.start()
                self.stop_command_button.setEnabled(True)
                return
            if kind == "windows": result = {"windows": windows_assistance.list_visible_windows()}
            elif kind == "screenshot":
                data = windows_assistance.capture_screenshot(task.get("window_id", ""))
                import base64
                result = {"mime_type": "image/jpeg", "data_base64": base64.b64encode(data).decode("ascii"), "description": "Windows remote screenshot"}
            elif kind == "diagnostic":
                if task.get("operation") == "system_summary": result = windows_assistance.system_summary()
                elif task.get("operation") == "visible_windows": result = {"windows": windows_assistance.list_visible_windows()}
                elif task.get("operation") == "running_processes": result = {"processes": windows_assistance.list_processes()}
                else: raise ValueError("Diagnostic operation is not supported")
            else: raise ValueError("Assistance action is not supported")
            self.status.setText("Sharing the remote action result…")
        except Exception as exc:
            result = {"error": str(exc)[:300]}
        self.worker.respond({"result": result})

    def _command_finished(self, result):
        self.stop_command_button.setEnabled(False)
        if isinstance(result, dict) and result.get("timed_out"):
            self.command_status.setText("PowerShell command timed out after 35 seconds.")
        elif isinstance(result, dict) and result.get("cancelled"):
            self.command_status.setText("PowerShell process stopped.")
        elif isinstance(result, dict) and result.get("error"):
            self.command_status.setText("PowerShell command failed to start or run.")
        else:
            privilege = "administrator" if isinstance(result, dict) and result.get("elevated") else "standard user"
            self.command_status.setText(f"Remote command finished ({privilege}); output shared with the connected supporter.")
        if self.worker and self.worker.isRunning():
            self.worker.respond({"result": result})

    def _stop_command(self):
        if self.command_thread and self.command_thread.isRunning():
            self.command_thread.cancel()
            self.stop_command_button.setEnabled(False)
            self.command_status.setText("Stopping the approved PowerShell command…")

    def _toggle_control(self):
        if not self.worker: return
        paused = not self.worker._control_paused.is_set()
        self.worker.set_control_paused(paused)
        if paused:
            self._stop_command()
        self.pause_button.setText("Resume access" if paused else "Pause access")
        self.control_status.setText("Remote access paused locally — all screenshots, commands, diagnostics, and input are blocked" if paused else "Remote access active — Pause blocks all remote actions")

    def _remote_pause_detected(self):
        self._stop_command()
        self.pause_button.setText("Resume access")
        self.control_status.setText("Remote access paused by the supporter. You can resume it or disconnect.")

    def _disconnect(self):
        if self.command_thread and self.command_thread.isRunning():
            self.command_thread.cancel()
            self.stop_command_button.setEnabled(False)
        if self.worker and self.worker.isRunning():
            self.worker.stop(); self.disconnect_button.setEnabled(False); self.status.setText("Disconnecting and revoking device access…")

    def _finished(self):
        self.start_button.setEnabled(True); self.relay_url.setEnabled(True); self.disconnect_button.setEnabled(False); self.pause_button.setEnabled(False); self.stop_command_button.setEnabled(False)
        self.access.setText("Access: none")
        self.control_status.setText("Remote access inactive")
        self.command_status.setText("No command running")
        self.pause_button.setText("Pause access")

    def closeEvent(self, event):
        self._disconnect()
        if self.worker and self.worker.isRunning():
            if not self.worker.wait(7_000):
                event.ignore()
                self.status.setText("Waiting for the relay to confirm disconnect…")
                self.worker.finished.connect(self.close)
                return
        if self.command_thread and self.command_thread.isRunning():
            self.command_thread.cancel()
            self.command_thread.wait(3_000)
        super().closeEvent(event)


def main():
    app = QApplication([])
    app.setApplicationName("Agentic Remote Assistance")
    app.setOrganizationName("Agentic Remote Assistance")
    app.setStyleSheet("""
        QWidget { background: #171a21; color: #e8edf4; font-size: 10pt; }
        QLineEdit { background: #242a34; border: 1px solid #485465; border-radius: 5px; padding: 7px; }
        QPushButton { background: #303947; border: 1px solid #536174; border-radius: 5px; padding: 7px 12px; }
        QPushButton:hover { background: #3c4859; }
        QPushButton:disabled { color: #87909c; }
        QPushButton#PrimaryButton { background: #147d82; }
        QLabel#SectionTitle { font-size: 14pt; font-weight: 600; }
        QLabel#SubInfo { color: #b8c2ce; }
    """)
    dialog = RemoteAssistanceDialog(None)
    dialog.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
