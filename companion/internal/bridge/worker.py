"""Read-only Calibre web worker with a transactionally consistent catalogue.

Executed by calibre-debug, using installed Calibre APIs. It does not invoke
calibre-server's single-writer launcher or disable its instance guard.
"""
import json
import os
from pathlib import Path
import signal
import sqlite3
import sys
import time


def snapshot(source, destination):
    deadline = time.monotonic() + 15
    def progress(status, remaining, total):
        if time.monotonic() > deadline:
            raise TimeoutError('The library is busy. Try refreshing the catalogue later.')
    with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=3) as src:
        with sqlite3.connect(destination) as dst:
            src.backup(dst, pages=128, progress=progress, sleep=0.05)
    destination.chmod(0o600)


def main():
    base = Path(sys.argv[-1]).resolve()
    config = json.loads((base / 'config.json').read_text())
    library = Path(config['library'])
    catalogue = base / 'catalogue.db'
    snapshot(library / 'metadata.db', catalogue)
    os.environ['CALIBRE_OVERRIDE_DATABASE_PATH'] = str(catalogue)

    from calibre.db.cache import Cache
    from calibre.db.legacy import create_backend
    from calibre.gui2 import ensure_app, load_builtin_fonts
    from calibre.srv.library_broker import LibraryBroker
    from calibre.srv.standalone import Server, create_option_parser

    class ReadOnlyBroker(LibraryBroker):
        def init_library(self, library_path, is_default_library):
            database = Cache(create_backend(library_path, read_only=True,
                                             load_user_formatter_functions=False))
            database.init()
            return database

    arguments = ['--listen-on=127.0.0.1', '--port=' + str(config['local_port']),
                 '--disable-auth', '--disable-local-write', '--trusted-ips=',
                 '--disable-fallback-to-detected-interface', '--disable-use-bonjour',
                 '--url-prefix=']
    options, _ = create_option_parser().parse_args(arguments)
    broker = ReadOnlyBroker([str(library)])
    ensure_app()
    load_builtin_fonts()
    server = Server(broker, options)
    signal.signal(signal.SIGTERM, lambda *_: server.stop())
    signal.signal(signal.SIGINT, lambda *_: server.stop())
    try:
        server.serve_forever()
    finally:
        broker.close()


if __name__ == '__main__':
    main()
