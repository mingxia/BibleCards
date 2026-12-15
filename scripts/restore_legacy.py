#!/usr/bin/env python3
"""Restore the exact historical V6.7 standalone HTML and verify integrity."""
import json,base64,hashlib,gzip
from pathlib import Path
base=Path(__file__).resolve().parents[1]/'research/legacy'
m=json.loads((base/'manifest.json').read_text(encoding='utf8'))
z=base64.b64decode((base/m['archive_file']).read_text(encoding='ascii'),validate=True)
assert hashlib.sha256(z).hexdigest()==m['compressed_sha256']
raw=gzip.decompress(z)
assert hashlib.sha256(raw).hexdigest()==m['original_sha256']
(base/m['source_file']).write_bytes(raw)
print('Original V6.7 HTML restored and verified')