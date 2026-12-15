#!/usr/bin/env python3
"""Restore exact large research JSON source from GitHub-tracked compressed Base64 parts.
No network. Validates compressed and restored SHA256 before writing.
"""
import base64, gzip, hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
manifest_path=root/'research/nave/archive/manifest.json'
if not manifest_path.is_file():raise SystemExit('No research archive manifest found.')
m=json.loads(manifest_path.read_text(encoding='utf8'))
parts=[]
for name in m['parts']:
    p=manifest_path.parent/name
    parts.append(p.read_text(encoding='ascii').strip())
payload=base64.b64decode(''.join(parts),validate=True)
if hashlib.sha256(payload).hexdigest()!=m['compressed_sha256']:
    raise ValueError('Compressed archive hash mismatch')
data=gzip.decompress(payload)
if hashlib.sha256(data).hexdigest()!=m['restored_sha256']:
    raise ValueError('Restored research file hash mismatch')
out=root/m['restored_path'];out.parent.mkdir(parents=True,exist_ok=True)
out.write_bytes(data)
print(f'Restored {out.relative_to(root)} ({len(data)} bytes), SHA256 verified.')