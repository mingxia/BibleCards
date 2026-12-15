from bs4 import BeautifulSoup
from pathlib import Path
import re, json, calendar, collections
root=Path('/mnt/data'); months='|'.join(calendar.month_name[1:]); mode='MORNING|EVENING'; pat=re.compile(rf'^(?:({mode})\s+({months})\s+(\d+)|({months})\s+(\d+)\s+({mode}))$',re.I)
rows=[]; issues=[]
for p in sorted(root.glob('MORNING*.html')):
 ps=[' '.join(x.get_text(' ',strip=True).split()) for x in BeautifulSoup(p.read_bytes(),'html.parser').find_all('p')]; ps=[x for x in ps if x]; ps=[y for x in ps for y in re.split(r'(?<=\.)\s+(?=MORNING FEBRUARY 3$)',x)]; heads=[]
 for i,x in enumerate(ps):
  m=pat.fullmatch(x.lstrip(". "))
  if m:
   a,b,c,d,e,f=m.groups(); heads.append((i,(a or f).lower(),list(calendar.month_name).index((b or d).title()),int(c or e)))
  elif re.search(r'\b(?:MORNING|EVENING)\b',x,re.I) and len(x)<45 and re.search(months,x,re.I): print('unmatched heading',repr(x))
 for (i,period,month,day),j in zip(heads,[h[0] for h in heads[1:]]+[len(ps)]):
  body=ps[i+1:j]; rows.append(dict(date=f'{month:02}-{day:02}',period=period,source_heading=ps[i],source_file=p.name,source_paragraph=i+1,reference_paragraphs=[x for x in body if re.search(r'\d+\s*[:.]\s*\d+',x) and len(x)<600],raw_reference=body[-1],body_paragraph_count=len(body)))
counts=collections.Counter((r['date'],r['period']) for r in rows); expected={(f'{m:02}-{d:02}',p) for m in range(1,13) for d in range(1,calendar.monthrange(2000,m)[1]+1) for p in ['morning','evening']}; print('count',len(rows),'missing',sorted(expected-counts.keys()),'duplicates',[k for k,v in counts.items() if v>1]); print('multiple ref paragraphs',[(r['source_heading'],r['reference_paragraphs']) for r in rows if len(r['reference_paragraphs'])!=1][:15]);
(root/'daily-light-round2.json').write_text(json.dumps({'status':'raw extraction; not validated','entries':rows,'missing':sorted(expected-counts.keys()),'duplicates':[k for k,v in counts.items() if v>1]},ensure_ascii=False,indent=2))