"""Run with calibre-debug -e in an isolated CALIBRE_CONFIG_DIRECTORY."""
import json
import os
from pathlib import Path
import zipfile

from qt.core import QApplication, QWidget
from calibre.customize.ui import find_plugin

plugin = find_plugin('Calibre Tailnet')
assert plugin is not None, 'Plugin did not install'
with plugin:
    from calibre_plugins.calibre_tailnet.ui import TailnetDialog
    from calibre_plugins.calibre_tailnet.core import Service
    app = QApplication.instance() or QApplication([])

    class Database:
        library_path = os.environ['TAILNET_TEST_LIBRARY']

    class FakeGUI(QWidget):
        current_db = Database()

    gui = FakeGUI()
    service = Service(Path(os.environ['CALIBRE_CONFIG_DIRECTORY']) / 'test-home')
    dialog = TailnetDialog(gui, plugin.load_resources, service)
    assert dialog.summary.text() == 'Sharing is stopped.'
    assert not dialog.open_button.isEnabled()
    service.prepare()
    (service.base / 'status.json').write_text(json.dumps({'state': 'Running', 'url': 'http://calibre-books.test.ts.net:8081/'}))
    dialog.refresh()
    assert dialog.open_button.isEnabled()
    assert dialog.link.text() == 'http://calibre-books.test.ts.net:8081/'
    service.install_binary(plugin.load_resources)
    assert service.binary.is_file()
    dialog.show()
    app.processEvents()
    screenshot = os.environ.get('TAILNET_SCREENSHOT')
    if screenshot:
        dialog.grab().save(screenshot)
    dialog.close()
    print('Plugin installed, dialog rendered, status controls and bundled helper verified.')
