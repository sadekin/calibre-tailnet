import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import plistlib
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tailnet_core', ROOT / 'plugin/core.py')
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.service = core.Service(self.home)
        self.library = self.home / 'Library with spaces'
        self.library.mkdir()
        (self.library / 'metadata.db').touch()
        self.server = self.home / 'calibre-server'
        self.server.write_text('#!/bin/sh\n')
        self.server.chmod(0o700)

    def save(self):
        return self.service.save_config(self.library, self.server, 'calibre-books', 18181, 8081)

    def test_config_private_and_validated(self):
        expected = self.save()
        self.assertEqual(self.service.config(), expected)
        self.assertEqual((self.service.base / 'config.json').stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.service.base.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(ValueError):
            self.service.save_config(self.library, self.server, 'evil.host', 18181, 8081)

    def test_integrity_before_install(self):
        data = b'test executable'
        name = 'calibre-tailnet-darwin-arm64'
        manifest = {'version': core.VERSION, 'sha256': {name: hashlib.sha256(data).hexdigest()}}
        resources = {'resources/' + name: data, 'resources/manifest.json': json.dumps(manifest).encode()}
        with patch.object(platform, 'system', return_value='Darwin'), patch.object(platform, 'machine', return_value='arm64'):
            self.service.install_binary(lambda names: resources)
            self.assertEqual(self.service.binary.read_bytes(), data)
            resources['resources/' + name] = b'changed'
            with self.assertRaisesRegex(RuntimeError, 'integrity'):
                self.service.install_binary(lambda names: resources)
        self.assertEqual(self.service.binary.read_bytes(), data)

    def test_stale_status_cannot_claim_running(self):
        self.service.prepare()
        path = self.service.base / 'status.json'
        path.write_text('{"state":"Running","auth_url":"secret"}')
        os.utime(path, (time.time() - 30,) * 2)
        self.assertEqual(self.service.status()['state'], 'Stopped')
        self.assertNotIn('secret', json.dumps(self.service.diagnostics()))

    def test_stop_disables_next_login(self):
        self.service.agent.parent.mkdir(parents=True)
        self.service.agent.touch()
        with patch.object(self.service, 'is_running', return_value=False):
            self.service.stop()
        self.assertFalse(self.service.agent.exists())
        self.assertEqual(self.service.status()['state'], 'Stopped')

    def test_launch_agent_uses_argument_array(self):
        self.save()
        core.atomic_write(self.service.binary, b'fake', 0o700)
        result = subprocess.CompletedProcess([], 0, '', '')
        with patch.object(self.service, 'is_running', return_value=False), patch.object(self.service, '_launchctl', return_value=result) as launch:
            self.service.start(True)
            launch.assert_called_once_with('bootstrap', self.service.domain, str(self.service.agent))
        agent = plistlib.loads(self.service.agent.read_bytes())
        self.assertEqual(agent['ProgramArguments'], [str(self.service.binary), 'run', '--data-dir', str(self.service.base)])
        self.assertEqual(agent['KeepAlive'], {'SuccessfulExit': False})
        self.assertNotIn('sh', agent['ProgramArguments'])

    def test_uninstall_retains_identity_and_books(self):
        self.save()
        identity = self.service.base / 'node'
        identity.mkdir()
        (identity / 'tailscaled.state').write_text('private')
        with patch.object(self.service, 'is_running', return_value=False):
            self.service.uninstall()
        self.assertTrue((identity / 'tailscaled.state').exists())
        self.assertTrue((self.library / 'metadata.db').exists())

    def test_url_allowlists(self):
        self.assertTrue(core.valid_login_url('https://login.tailscale.com/a/123'))
        self.assertFalse(core.valid_login_url('https://login.tailscale.com.evil/a/123'))
        self.assertFalse(core.valid_login_url('https://user@login.tailscale.com/a/123'))
        self.assertTrue(core.valid_library_url('http://calibre-books.test.ts.net:8081/'))
        self.assertFalse(core.valid_library_url('file:///etc/passwd'))
        self.assertFalse(core.valid_library_url('http://public.example:8081/'))


if __name__ == '__main__':
    unittest.main()
