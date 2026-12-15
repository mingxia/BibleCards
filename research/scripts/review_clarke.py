import json,re,collections
from pathlib import Path
from bs4 import BeautifulSoup
root=Path(__file__).parent
# reuse mapping and actual Chinese verse bounds from previous extractor without running its extraction
exec((root/'extract_clarke.py').read_text().split('sections=[]; issues=[]')[0])
d=json.loads((root/'clarke-round5.json').read_text()); audit=[]; unresolved=[]; notes=[]
source=BeautifulSoup(next(root.glob('PRECIOUS*html')).read_bytes(),'lxml')
source_text={' '.join(p.stripped_strings) for p in source.find_all('p')}
def parse(raw):
 out=[]; book=ch=None
 for part in raw.split(';'):
  part=part.strip(); m=pat.fullmatch(part)
  if m: book,c,vs=m.groups(); book=mp[book.lower()]; ch=int(c)
  elif re.fullmatch(r'2John\s+8,\s*9',part,re.I): book=mp['2john'];ch=1;vs='8,9'
  elif re.fullmatch(r'\d+:\s*[\d, -]+',part) and book: c,vs=part.split(':');ch=int(c)
  elif re.fullmatch(r'[\d, -]+',part) and book: vs=part
  else: return None
  if vs is None: return None
  vv=[]
  for z in vs.split(','):
   a,e=map(int,[z.split('-')[0],z.split('-')[-1]]);vv.extend(range(a,e+1))
  if not vv or any(v not in lookup[book,ch] for v in vv):return None
  out.append(dict(raw=raw,book=book,chapter=ch,verses=vv,missing=[]))
 return out
for s in d['sections']:
 for n,p in enumerate(s['paragraphs']):
  t=p['text']; assert t in source_text
  if not p['references']:
   raws=re.findall(r'\(([^()]*)\)',t)
   if t.endswith('(Isaiah 51:4, 5, 16'): raws=['Isaiah 51:4, 5, 16']
   r=parse(raws[-1]) if raws else None
   if r: p['references']=r;audit.append(dict(section=s['id'],paragraph=n,raw=raws[-1],references=r,evidence='explicit source citation; missing closing parenthesis' if t.endswith('16') else 'explicit source citation; compound syntax'))
   else: unresolved.append(dict(section=s['id'],paragraph=n,text=t))
  m=re.search(r'\)\.\s*((?:To the same purpose|See|Also see).*)',t,re.I)
  if m: p['editorial_note']=m.group(1);notes.append(dict(section=s['id'],paragraph=n,note=m.group(1)))
refs=[r for s in d['sections'] for p in s['paragraphs'] for r in p['references']]
report=dict(sections=len(d['sections']),paragraphs=sum(len(s['paragraphs']) for s in d['sections']),references=len(refs),valid_bounds=sum(bool(r['verses']) and all(v in lookup[r['book'],r['chapter']] for v in r['verses']) for r in refs),recovered_paragraphs=len(audit),unresolved= len(unresolved),editorial_notes=len(notes),semantic_validation='not performed exhaustively')
d['report']=report
for name,obj in [('clarke-round6.json',d),('clarke-round6-audit.json',dict(report=report,corrections=audit,unresolved=unresolved,editorial_notes=notes))]: (root/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
print(report);print(unresolved)