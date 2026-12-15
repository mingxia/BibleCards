#!/usr/bin/env python3
"""Verify restored Nave archive and extract all 106 candidates without altering runtime."""
import json, hashlib, subprocess, sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
subprocess.run([sys.executable,str(root/'scripts/restore_research.py')],check=True)
src=root/'research/nave/nave-round10.json'
inv=json.loads((root/'research/nave/nave-round12-inventory.json').read_text())
data=json.loads(src.read_text())
topics=data['topics']
assert len(topics)==5322
by_id={t['id']:t for t in topics}
ids=[t['id'] for t in inv['candidates']]
assert len(ids)==len(set(ids))==106
assert all(i in by_id for i in ids)
out={'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'topics':[by_id[i] for i in ids]}
dest=root/'research/nave/nave-round19-full-candidates.json'
dest.write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(f'Extracted {len(ids)} candidates to {dest}')
