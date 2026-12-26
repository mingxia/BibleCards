import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'public/data'
b=json.loads((root/'bible-cards.json').read_text());d=json.loads((root/'daily.json').read_text());t=json.loads((root/'topic-library.json').read_text())
assert len(b['books'])==66
assert len(b['cards'])==16255
assert d['schemaVersion']==1 and d['status']=='reviewed-reference-mapping'
assert len(d['entries'])==732
assert {x['period'] for x in d['entries']}=={'morning','evening'}
assert len({(e['date'],e['period']) for e in d['entries']})==732
assert t['status']=='reviewed' and len(t['topics'])==37 and len(t['passages'])==620
assert not (root/'topics.json').exists(), 'Legacy topic format must not exist in runtime data'
for e in d['entries']:
 assert 'cardIds' not in e and e['groups']
 for g in e['groups']:
  assert g['rows'] and all(0<=i<len(b['cards']) and 0<=j<len(b['cards'][i][7]) for i,j in g['rows'])
print(f"OK: {len(b['books'])} books / {len(b['cards'])} cards / {len(t['topics'])} reviewed topics / {len(d['entries'])} daily entries")