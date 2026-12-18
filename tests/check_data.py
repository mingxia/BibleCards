import json
from pathlib import Path
root=Path(__file__).resolve().parents[1]/'public/data'
b=json.loads((root/'bible-cards.json').read_text());d=json.loads((root/'daily.json').read_text());t=json.loads((root/'topic-library.json').read_text())
assert len(b['books'])==66
assert len(b['cards'])==16255
assert len(d)==732
assert {x['period'] for x in d}=={'morning','evening'}
assert len({(e['date'],e['period']) for e in d})==732
assert t['status']=='reviewed' and len(t['topics'])==37 and len(t['passages'])==620
assert not (root/'topics.json').exists(), 'Legacy topic format must not exist in runtime data'
for e in d:
 assert e['cardIds'] and all(0<=i<len(b['cards']) for i in e['cardIds'])
print(f"OK: {len(b['books'])} books / {len(b['cards'])} cards / {len(t['topics'])} reviewed topics / {len(d)} daily entries")