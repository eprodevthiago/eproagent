import hashlib, json, sys
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'release_manifest.json').read_text(encoding='utf-8'))
failed=False
for name,digest in manifest['files'].items():
    p=root/name
    ok=p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==digest
    print(('OK ' if ok else 'FAIL ')+name)
    failed |= not ok
print('Integridade da distribuicao:', 'FAIL' if failed else 'OK')
sys.exit(int(failed))
