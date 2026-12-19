"""Platform and state management; deliberately independent of Calibre/Qt."""
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import re
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

LABEL = 'local.calibre.tailnet'
VERSION = '0.1.1'


def atomic_write(path, data, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temporary = tempfile.mkstemp(prefix='.tailnet-', dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def valid_login_url(value):
    try:
        url = urlsplit(value)
        return (url.scheme == 'https' and url.netloc == 'login.tailscale.com'
                and url.path.startswith('/a/'))
    except ValueError:
        return False


def valid_library_url(value):
    try:
        url = urlsplit(value)
        return (url.scheme == 'http' and url.username is None
                and url.hostname is not None and url.port is not None
                and (url.hostname.endswith('.ts.net')
                     or re.fullmatch(r'100\.(?:\d{1,3}\.){2}\d{1,3}', url.hostname)))
    except (ValueError, TypeError):
        return False


class Service:
    def __init__(self, home=None):
        self.home = Path(home) if home else Path.home()
        self.base = self.home / 'Library/Application Support/CalibreTailnet'
        self.binary = self.base / 'bin/calibre-tailnet'
        self.agent = self.home / 'Library/LaunchAgents' / (LABEL + '.plist')
        self.domain = 'gui/' + str(os.getuid())

    def prepare(self):
        self.base.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.base.chmod(0o700)

    def config(self):
        try:
            return json.loads((self.base / 'config.json').read_text())
        except (OSError, ValueError):
            return {}

    def save_config(self, library, server, hostname, local_port, remote_port):
        library, server = Path(library).resolve(), Path(server).resolve()
        if not (library / 'metadata.db').is_file():
            raise ValueError('Choose a Calibre library containing metadata.db.')
        if not server.is_file() or not os.access(server, os.X_OK):
            raise ValueError('Cannot find the calibre-server executable.')
        if not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', hostname):
            raise ValueError('Use a hostname with lowercase letters, numbers and internal hyphens.')
        if any(not 1024 <= int(p) <= 65535 for p in (local_port, remote_port)):
            raise ValueError('Ports must be between 1024 and 65535.')
        self.prepare()
        data = dict(library=str(library), calibre_server=str(server), hostname=hostname,
                    local_port=int(local_port), remote_port=int(remote_port))
        atomic_write(self.base / 'config.json', json.dumps(data, indent=2).encode())
        return data

    def install_binary(self, resource_loader):
        architecture = {'arm64': 'arm64', 'aarch64': 'arm64', 'x86_64': 'amd64'}.get(platform.machine())
        if platform.system() != 'Darwin' or architecture is None:
            raise RuntimeError('This release supports macOS on Apple silicon and Intel.')
        name = 'calibre-tailnet-darwin-' + architecture
        names = ['resources/' + name, 'resources/manifest.json']
        resources = resource_loader(names)
        payload = resources.get(names[0])
        manifest = json.loads(resources.get(names[1], b'{}'))
        if not payload or manifest.get('version') != VERSION:
            raise RuntimeError('The plugin ZIP is missing its matching companion. Download a release ZIP.')
        digest = hashlib.sha256(payload).hexdigest()
        if manifest.get('sha256', {}).get(name) != digest:
            raise RuntimeError('Companion integrity check failed. Download a fresh release ZIP.')
        self.prepare()
        atomic_write(self.binary, payload, 0o700)

    def status(self):
        path = self.base / 'status.json'
        try:
            data = json.loads(path.read_text())
            if time.time() - path.stat().st_mtime > 30:
                return {'state': 'Stopped', 'error': 'Background service is not reporting. Start it again.'}
            return data
        except FileNotFoundError:
            return {'state': 'Stopped'}
        except (OSError, ValueError):
            return {'state': 'Error', 'error': 'Cannot read service status. Stop and start the service.'}

    def _launchctl(self, *args):
        return subprocess.run(['/bin/launchctl', *args], capture_output=True, text=True, timeout=8)

    def is_running(self):
        return self._launchctl('print', self.domain + '/' + LABEL).returncode == 0

    def stop(self):
        if self.is_running():
            result = self._launchctl('bootout', self.domain + '/' + LABEL)
            if result.returncode:
                raise RuntimeError(result.stderr.strip() or 'Could not stop background sharing.')
            for _ in range(40):
                if not self.is_running():
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError('The background service is still stopping. Try again shortly.')
        self.agent.unlink(missing_ok=True)
        self.prepare()
        atomic_write(self.base / 'status.json', b'{"state":"Stopped"}')

    def start(self, at_login=True):
        if not self.binary.is_file():
            raise RuntimeError('Install the companion first.')
        self.stop()
        self.agent.parent.mkdir(parents=True, exist_ok=True)
        agent = dict(Label=LABEL, ProgramArguments=[str(self.binary), 'run', '--data-dir', str(self.base)],
                     RunAtLoad=True, KeepAlive={'SuccessfulExit': False}, ThrottleInterval=15, ExitTimeOut=15,
                     StandardOutPath=str(self.base / 'service.log'),
                     StandardErrorPath=str(self.base / 'service-error.log'),
                     EnvironmentVariables={'PATH': '/usr/bin:/bin:/usr/sbin:/sbin'})
        # RunAtLoad starts now. Persistence at subsequent logins is controlled
        # by keeping or removing the on-disk agent after bootstrap.
        atomic_write(self.agent, plistlib.dumps(agent))
        result = self._launchctl('bootstrap', self.domain, str(self.agent))
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'macOS could not start the companion.')
        if not at_login:
            self.agent.unlink()
        atomic_write(self.base / 'settings.json', json.dumps({'at_login': at_login}).encode())

    def at_login(self):
        try:
            return bool(json.loads((self.base / 'settings.json').read_text()).get('at_login', True))
        except (OSError, ValueError):
            return True

    def account_command(self, action):
        if action not in ('login', 'logout'):
            raise ValueError('Unsupported account action.')
        result = subprocess.run([str(self.binary), action, '--data-dir', str(self.base)],
                                capture_output=True, text=True, timeout=9)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or 'Account operation failed.')

    def uninstall(self):
        self.stop()
        self.agent.unlink(missing_ok=True)
        self.binary.unlink(missing_ok=True)
        # Node identity and credentials are retained; deletion is explicit.

    def diagnostics(self):
        status = self.status()
        return {'plugin_version': VERSION, 'system': platform.system(),
                'architecture': platform.machine(), 'state': status.get('state'),
                'health': status.get('health', []), 'companion_installed': self.binary.exists()}
