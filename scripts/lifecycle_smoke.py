#!/usr/bin/env python3
"""Exercise actual launchd start/stop and a read-only worker, without sign-in."""
import importlib.util
from pathlib import Path
import socket
import tempfile
import time
import urllib.request
import os
import zipfile

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tailnet_core', root / 'plugin/core.py')
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)
core.LABEL = 'local.calibre.tailnet.smoke'
with tempfile.TemporaryDirectory(prefix='ct-', dir='/tmp') as directory:
    service = core.Service(directory)
    with socket.socket() as reservation:
        reservation.bind(('127.0.0.1', 0))
        port = reservation.getsockname()[1]
    service.save_config(os.environ['TAILNET_TEST_LIBRARY'], '/Applications/calibre.app/Contents/MacOS/calibre-server', 'calibre-tailnet-smoke', port, 8081)
    with zipfile.ZipFile(root / 'dist/Calibre-Tailnet-0.1.0.zip') as archive:
        service.install_binary(lambda names: {name: archive.read(name) for name in names})
    try:
        service.start(at_login=False)
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            status = service.status()
            if status.get('state') == 'NeedsLogin':
                break
            if status.get('state') == 'Error':
                raise RuntimeError(status.get('error'))
            time.sleep(0.3)
        else:
            raise RuntimeError('Companion did not reach sign-in state')
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/opds', timeout=5) as response:
            assert response.status == 200
        assert not service.agent.exists(), 'Session-only mode persisted at login'
        print('LaunchAgent started; private worker served OPDS; tsnet reached sign-in state.')
    finally:
        service.stop()
        # launchd may still be allowing the worker's graceful shutdown.
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            with socket.socket() as probe:
                if probe.connect_ex(('127.0.0.1', port)):
                    break
            time.sleep(0.2)
        else:
            raise RuntimeError('Worker listener survived Stop sharing')
        assert not service.is_running()
        print('Stop removed registration and stopped the worker listener.')
