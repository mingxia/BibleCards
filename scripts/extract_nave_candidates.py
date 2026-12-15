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
dest=root/'research/nave/full-candidates'
dest.mkdir(parents=True,exist_ok=True)
slugs={'人生处境':'life-circumstances','家庭与人际':'family-relationships','品格与德行':'character-virtues','核心信仰':'core-faith','灵性生活':'spiritual-life','生命与盼望':'life-hope'}
for category,slug in slugs.items():
    rows=[by_id[t['id']] for t in inv['candidates'] if t['category']==category]
    (dest/(slug+'.json')).write_text(json.dumps({'category':category,'topics':rows},ensure_ascii=False),encoding='utf8')
    print(slug,len(rows))
print(f'Extracted {len(ids)} candidates to {dest}')
