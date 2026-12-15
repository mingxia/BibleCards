import json,collections,re,pathlib
from bs4 import BeautifulSoup
root=pathlib.Path(__file__).parent
b=json.loads(BeautifulSoup(next(root.glob('*V6.7*html')).read_text(),'html.parser').find(id='bibleData').string)
lookup=collections.defaultdict(set)
for i,c,*rest in b['cards']:
 for v,t in rest[-1]:
  m=re.fullmatch(r'(\d+)(?:-(\d+))?',str(v))
  if m: lookup[b['books'][i][0],c].update(range(int(m[1]),int(m[2] or m[1])+1))
books='Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev'.split()
assert len(books)==len(b['books'])==66
mapping=dict(zip(books,[a[0] for a in b['books']]))
x=json.loads((root/'nave-round7-xml.json').read_text()); counts=collections.Counter(); kinds=collections.Counter(); issues=[]; unique=set(); affected=set()
for t in x:
 for p in t['paragraphs']:
  for r in p['references']:
   _,book,c,v,d,w=r['parsed'].split('|'); c,v,d,w=map(int,(c,v,d,w)); code=mapping.get(book); kind='chapter_range' if d and not v else 'verse_range' if d else 'verse' if v else 'chapter'; kinds[kind]+=1
   status='valid'; missing=[]; keys=[]
   if not code: status='outside_66_books'
   elif not c or (d and d<c) or (d==c and w and w<v): status='invalid_range'
   else:
    for ch in range(c,(d or c)+1):
     available=lookup.get((code,ch),set())
     if not available: missing.append([ch,None]); continue
     lo=(v or 1) if ch==c else 1; hi=(w or max(available)) if d and ch==d else v if not d and v else max(available)
     if hi<lo: missing.append([ch,lo]); continue
     for n in range(lo,hi+1):
      if n not in available: missing.append([ch,n])
      else: keys.append((code,ch,n))
    if missing: status='missing_verse_or_chapter'
   r['normalized']={'book':code,'start':[c,v],'end':[d,w] if d else None,'kind':kind,'status':status}
   counts[status]+=1
   if status=='valid': unique.update(keys)
   else:
    affected.add(t['id']); issues.append({'topic':t['topic'],'topic_id':t['id'],'paragraph':p['text'],'reference':r,'missing':missing})
report={'topics':len(x),'references':sum(counts.values()),'status':dict(counts),'kinds':dict(kinds),'affected_topics':len(affected),'unique_valid_verses':len(unique),'validation':'V6.7 embedded Chinese Bible; existence only; zero verse means entire chapter; no automatic correction'}
for name,obj in [('nave-round8.json',{'report':report,'topics':x}),('nave-round8-issues.json',{'report':report,'issues':issues})]: (root/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
print(report); print(json.dumps(issues[:8],ensure_ascii=False)[:5000])