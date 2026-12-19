from pathlib import Path
import json
import sys
import subprocess

from calibre.gui2 import error_dialog
from calibre.gui2.actions import InterfaceAction
from qt.core import (QApplication, QCheckBox, QDialog, QDialogButtonBox,
                     QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                     QPushButton, QSpinBox, QTimer, QUrl, QVBoxLayout, QPixmap)
from calibre.gui2 import open_url
from calibre_plugins.calibre_tailnet.core import Service, valid_library_url, valid_login_url


class TailnetAction(InterfaceAction):
    name = 'Calibre Tailnet'
    action_spec = ('Calibre Tailnet', None, 'Access your books privately from another device', None)

    def genesis(self):
        self.qaction.triggered.connect(self.show_dialog)

    def show_dialog(self):
        dialog = TailnetDialog(self.gui, self.interface_action_base_plugin.load_resources)
        dialog.exec()


class TailnetDialog(QDialog):
    def __init__(self, gui, resource_loader, service=None):
        super().__init__(gui)
        self.service = service or Service()
        self.loader = resource_loader
        self.setWindowTitle('Calibre Tailnet — private library access')
        self.resize(640, 540)
        layout = QVBoxLayout(self)
        intro = QLabel('Read your books away from home. Connect Tailscale on your phone, then open your private library link.')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        form = QFormLayout()
        saved = self.service.config()
        self.library = QLineEdit(saved.get('library') or str(gui.current_db.library_path))
        self.library.setReadOnly(True)
        library_row = QHBoxLayout()
        library_row.addWidget(self.library)
        current = QPushButton('Use current library')
        current.clicked.connect(lambda: self.library.setText(str(gui.current_db.library_path)))
        library_row.addWidget(current)
        form.addRow('Library to share', library_row)
        self.hostname = QLineEdit(saved.get('hostname', 'calibre-books'))
        form.addRow('Device name', self.hostname)
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        self.port.setValue(saved.get('remote_port', 8081))
        form.addRow('Private port', self.port)
        self.local_port = QSpinBox()
        self.local_port.setRange(1024, 65535)
        self.local_port.setValue(saved.get('local_port', 18181))
        form.addRow('Local server port', self.local_port)
        layout.addLayout(form)
        self.autostart = QCheckBox('Start sharing automatically when I log into this Mac')
        self.autostart.setChecked(self.service.at_login())
        layout.addWidget(self.autostart)
        privacy = QLabel('Read-only access. Anyone allowed by your Tailscale network policy can browse and download this library. Sharing continues after Calibre closes until you stop it here. Your Mac must stay awake and online.')
        privacy.setWordWrap(True)
        layout.addWidget(privacy)
        controls = QHBoxLayout()
        for label, fn in [('Save / refresh and start', self.start), ('Stop sharing', self.stop), ('Sign in', self.sign_in)]:
            button = QPushButton(label)
            button.clicked.connect(fn)
            controls.addWidget(button)
            if label == 'Sign in':
                self.login_button = button
        layout.addLayout(controls)
        self.link = QLineEdit()
        self.link.setReadOnly(True)
        self.link.setPlaceholderText('Your private address appears after sign-in')
        layout.addWidget(self.link)
        links = QHBoxLayout()
        self.copy_button = QPushButton('Copy link')
        self.copy_button.clicked.connect(lambda: QApplication.clipboard().setText(self.link.text()))
        self.open_button = QPushButton('Open library')
        self.open_button.clicked.connect(self.open_library)
        self.opds_button = QPushButton('Copy OPDS link')
        self.opds_button.clicked.connect(lambda: QApplication.clipboard().setText(self.link.text().rstrip('/') + '/opds'))
        self.qr_button = QPushButton("Show QR code")
        self.qr_button.clicked.connect(self.show_qr)
        for button in (self.copy_button, self.open_button, self.opds_button, self.qr_button):
            links.addWidget(button)
        layout.addLayout(links)
        maintenance = QHBoxLayout()
        diagnostics = QPushButton('Copy diagnostic summary')
        diagnostics.clicked.connect(lambda: QApplication.clipboard().setText(json.dumps(self.service.diagnostics(), indent=2)))
        logout = QPushButton('Sign out')
        logout.clicked.connect(self.sign_out)
        uninstall = QPushButton('Remove background service')
        uninstall.clicked.connect(self.uninstall)
        for button in (diagnostics, logout, uninstall):
            maintenance.addWidget(button)
        layout.addLayout(maintenance)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        layout.addWidget(close)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(2000)
        self.refresh()

    def attempt(self, operation):
        try:
            operation()
        except Exception as err:
            error_dialog(self, 'Calibre Tailnet', str(err), show=True)
        self.refresh()

    def start(self):
        def operation():
            # Stop before replacing the executable or changing shared libraries.
            self.service.stop()
            server = Path(sys.executable).with_name('calibre-server')
            self.service.save_config(self.library.text(), server, self.hostname.text().strip(), self.local_port.value(), self.port.value())
            self.service.install_binary(self.loader)
            self.service.start(self.autostart.isChecked())
        self.attempt(operation)

    def stop(self):
        self.attempt(self.service.stop)

    def sign_in(self):
        status = self.service.status()
        if valid_login_url(status.get('auth_url', '')):
            open_url(QUrl(status['auth_url']))
        else:
            self.attempt(lambda: self.service.account_command('login'))
            # Status updates asynchronously; refresh enables Sign in when ready.

    def sign_out(self):
        if QMessageBox.question(self, 'Sign out?', 'Disconnect this library from your Tailscale account?') == QMessageBox.StandardButton.Yes:
            self.attempt(lambda: self.service.account_command('logout'))

    def uninstall(self):
        if QMessageBox.question(self, 'Remove service?', 'Stop sharing and remove the background service? Your books and saved Tailscale identity will be retained.') == QMessageBox.StandardButton.Yes:
            self.attempt(self.service.uninstall)

    def open_library(self):
        if valid_library_url(self.link.text()):
            open_url(QUrl(self.link.text()))

    def show_qr(self):
        if not valid_library_url(self.link.text()):
            return
        def operation():
            data = subprocess.check_output([str(self.service.binary), 'qr', '--url', self.link.text()], timeout=5)
            image = QPixmap()
            if not image.loadFromData(data, 'PNG'):
                raise RuntimeError('Could not render QR code.')
            dialog = QDialog(self)
            dialog.setWindowTitle('Open your library on your phone')
            layout = QVBoxLayout(dialog)
            label = QLabel()
            label.setPixmap(image)
            layout.addWidget(label)
            layout.addWidget(QLabel('Connect Tailscale on your phone, then scan this code.'))
            dialog.exec()
        self.attempt(operation)

    def refresh(self):
        status = self.service.status()
        state = status.get('state', 'Stopped')
        labels = {'NeedsLogin': 'Sign in to Tailscale to connect this library.', 'NeedsMachineAuth': 'Approve this device in your Tailscale admin console.', 'Running': 'Your library is available privately through Tailscale.', 'Starting': 'Starting Calibre and the private connection…', 'Stopped': 'Sharing is stopped.', 'Error': 'The background service needs attention.'}
        message = labels.get(state, 'Connecting to your private network…')
        if status.get('error'):
            message += '\n' + status['error']
        if status.get('health'):
            message += '\n' + '\n'.join(status['health'])
        self.summary.setText(message)
        address = status.get('url') or status.get('ip_url') or ''
        self.link.setText(address if valid_library_url(address) else '')
        available = state == 'Running' and bool(self.link.text())
        for button in (self.copy_button, self.open_button, self.opds_button, self.qr_button):
            button.setEnabled(available)
        self.login_button.setEnabled(state not in ('Stopped', 'Error', 'Running'))
