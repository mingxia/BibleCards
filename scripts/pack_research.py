#!/usr/bin/env python3
"""Developer-only archive writer. Run after local source audits to update compressed parts."""
import base64,gzip,hashlib,json,sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
src=root/'research/nave/nave-round10.json'
if not src.is_file():raise SystemExit('Missing full Nave JSON')
raw=src.read_bytes();gz=gzip.compress(raw,compresslevel=9,mtime=0)
encoded=base64.b64encode(gz).decode('ascii')
archive=root/'research/nave/archive';archive.mkdir(parents=True,exist_ok=True)
for p in archive.glob('nave-round10.b64.part*'):p.unlink()
parts=[]
for i,pos in enumerate(range(0,len(encoded),650000)):
    name=f'nave-round10.b64.part{i:02d}';(archive/name).write_text(encoded[pos:pos+650000],encoding='ascii');parts.append(name)
m={'restored_path':'research/nave/nave-round10.json','restored_sha256':hashlib.sha256(raw).hexdigest(),'compressed_sha256':hashlib.sha256(gz).hexdigest(),'compression':'gzip+base64','parts':parts,'original_size_bytes':len(raw),'compressed_size_bytes':len(gz)}
(archive/'manifest.json').write_text(json.dumps(m,indent=2,ensure_ascii=False),encoding='utf8')
print(json.dumps({'parts':len(parts),'compressed_size':len(gz),'original_size':len(raw)}))