#!/usr/bin/env python3
"""Refuse a release tag that disagrees with the plugin/package versions."""
import ast
from pathlib import Path
import re
import sys
root = Path(__file__).resolve().parents[1]
expected = sys.argv[1].removeprefix('v')
plugin = ast.parse((root / 'plugin/__init__.py').read_text())
version = next(node.value for cls in plugin.body if isinstance(cls, ast.ClassDef)
               for node in cls.body if isinstance(node, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == 'version' for t in node.targets))
assert '.'.join(map(str, ast.literal_eval(version))) == expected, 'Plugin version mismatch'
for path in ['plugin/core.py', 'scripts/package.py']:
    found = re.search(r"VERSION = '([^']+)'", (root / path).read_text()).group(1)
    assert found == expected, path + ' version mismatch'
print('Release version:', expected)
