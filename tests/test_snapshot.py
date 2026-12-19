import hashlib
import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('worker', ROOT / 'companion/internal/bridge/worker.py')
worker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(worker)


class SnapshotTests(unittest.TestCase):
    def test_backup_includes_committed_wal_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            source = base / 'metadata.db'
            with sqlite3.connect(source) as writer:
                writer.execute('PRAGMA journal_mode=WAL')
                writer.execute('CREATE TABLE books (title TEXT)')
                writer.execute("INSERT INTO books VALUES ('Example')")
                writer.commit()
                before = hashlib.sha256(source.read_bytes()).hexdigest()
                target = base / 'catalogue.db'
                worker.snapshot(source, target)
                with sqlite3.connect(target) as reader:
                    self.assertEqual(reader.execute('SELECT title FROM books').fetchall(), [('Example',)])
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), before)
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)


if __name__ == '__main__':
    unittest.main()
