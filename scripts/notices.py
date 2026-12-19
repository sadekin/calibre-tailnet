#!/usr/bin/env python3
"""Include dependency license texts from the pinned Go module graph."""
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
result = subprocess.check_output(['go', 'list', '-m', '-json', 'all'], cwd=root / 'companion', text=True)
decoder = json.JSONDecoder()
notices = []
while result.strip():
    module, offset = decoder.raw_decode(result.lstrip())
    result = result.lstrip()[offset:]
    directory = module.get('Dir')
    if not directory or module.get('Main'):
        continue
    files = sorted(p for p in Path(directory).iterdir() if p.is_file() and p.name.lower().startswith(('license', 'copying', 'notice')))
    for path in files:
        notices.append(f'\n=== {module["Path"]} {module.get("Version", "")} / {path.name} ===\n' + path.read_text(errors='replace'))
output = root / 'build/THIRD_PARTY_NOTICES.txt'
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text('Third-party dependency notices (Go module graph)\n' + '\n'.join(notices))
print(output)
