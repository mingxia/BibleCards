import json,re,collections,calendar
from pathlib import Path
from bs4 import BeautifulSoup
p=Path(__file__).parent
D=json.loads((p/'daily-light-round3.json').read_text()); E=D['entries']; I=json.loads((p/'daily-light-round3-issues.json').read_text())['issues']
b=json.loads(BeautifulSoup(next(p.glob('*V6.7*html')).read_text(),'html.parser').find(id='bibleData').string); L={}
for i,c,*rest in b['cards']:
 for v,t in rest[-1]:
  if re.fullmatch(r'\d+(?:-\d+)?',v):
   for n in range(int(v.split('-')[0]),int(v.split('-')[-1])+1): L[b['books'][i][0],c,n]=t
files={}
for f in p.glob('MORNING*html'):
 ps=[' '.join(x.get_text(' ',strip=True).split()) for x in BeautifulSoup(f.read_bytes(),'html.parser').find_all('p')]; files[f.name]=[y for x in ps if x for y in re.split(r'(?<=\.)\s+(?=MORNING FEBRUARY 3$)',x)]
# exact raw substitutions, manually reviewed against English excerpts
fix={'02-04e':('Rom . 14:30','Rom . 14:13','Let us not ... judge one another any more'), '03-03e':('Mark 25:21','Matt . 25:21','Well done, thou good and faithful servant'), '03-26m':('MATT . 23:14,13','MATT . 25:14,15','The kingdom of heaven is as a man travelling into a far country'), '04-01m':('II Cor . 6:10;7,4','II Cor . 6:10. II Cor . 7:4','Sorrowful, yet always rejoicing; ... exceeding joyful in all our tribulation'), '04-16m':('PSA . 31:32','PSA . 31:22','I said in my haste, I am cut off'), '04-18m':('Phi . 2:57','Phi . 2:5-7','Let this mind be in you'), '07-09m':('Col . 3:27','Gal . 3:27','As many of you as have been baptized into Christ'), '08-08e':('Eze . 6:27,37','Eze . 36:27,37','I will put my Spirit within you'), '08-15e':('II Cor . 6:17,l5','II Cor . 6:17,18','ye shall be my sons and daughters'), '08-21e':('Psa . 28:26','Prov . 28:26','He that trusteth in his own heart is a fool'), '08-22e':('I Cor . 1:33','I Cor . 1:30','who of God is made unto us wisdom'), '10-01e':('Matt . 4:28','Mark 4:28','First the blade, then the ear'), '10-25m':('Mark 18:19,20','Matt . 18:19,20','where two or three are gathered together'), '10-26e':('Gal . 5:24-27','Gal . 5:24-26','Let us not be desirous of vain glory')}
# reuse parser definitions without executing previous script
s=(p/'validate_daily_light.py').read_text(); exec(s[s.index("alias="):s.index('issues=[]; out=[]')].replace("print(b['books'][-8:]); ",''))
changes=[]; pending=[]
for e in E:
 key=e['date']+e['period'][0]; raw=e['raw_reference']; body=files[e['source_file']][e['source_paragraph']:e['source_paragraph']+e['body_paragraph_count']-1]; t=raw; evidence=None
 if key in fix:
  old,new,evidence=fix[key]; assert old in t; t=t.replace(old,new)
 t=re.sub(r'\bCo1\s*\.', 'Col .',t,flags=re.I); t=re.sub(r'(?<=[:,-])l(?=\d|\b)|\bl(?=\d+\s*:)', '1',t); t=re.sub(r'(?<=\d)l(?=\d)|\bl(?=\s*:)', '1',t); t=t.replace('8:.28','8:28'); t=re.sub(r'\b((?:II|III)\s+John|Jude)\s+(?=\d+(?:[,.-]|$))(?!\d+\s*:)',r'\1 1:',t,flags=re.I); t=re.sub(r'\s*\(marg\.\)', '',t); t=re.sub('[‑–—−]','-',t); t=re.sub(r'(?<=\d)\s*\.\s*(?=\d)',':',t); t=re.sub(r'(?<=\d)-l(?=\d)','-1',t)
 refs=[]; gaps=[]; pos=0
 for m in pat.finditer(t):
  if re.search('[A-Za-z0-9]',t[pos:m.start()]): gaps.append(t[pos:m.start()]); pos=m.start()
  pos=m.end(); n,book,ch,vs=m.groups(); code=a[book.lower()]; code=({'I':'1','II':'2','III':'3'}.get(n.upper(),n)+code if n else code); code=code.replace('JHN','JN') if code[:1].isdigit() else code; ch=int(ch); vv=[]
  for part in vs.split(','):
   z=[int(x) for x in part.split('-')]; vv.extend(range(z[0],z[-1]+1))
  refs.append(dict(raw=m.group(),book=code,chapter=ch,verses=vv,missing=[v for v in vv if (code,ch,v) not in L]))
 if re.search('[A-Za-z0-9]',t[pos:]): gaps.append(t[pos:])
 if refs!=e['references'] or gaps!=e['unparsed']:
  changes.append(dict(date=e['date'],period=e['period'],original=raw,normalized=t,english_evidence=evidence,english_body=body,changed_chinese=[dict(book=r['book'],chapter=r['chapter'],verses=r['verses'],text=[L.get((r['book'],r['chapter'],v)) for v in r['verses']]) for r in refs if r not in e['references']]))
 e.update(references=refs,unparsed=gaps,normalized_reference=t)
 if gaps or any(r['missing'] for r in refs): pending.append(dict(date=e['date'],period=e['period'],gaps=gaps,missing=[r for r in refs if r['missing']]))
# date order evidence; first occurrence morning
sep=[e for e in E if e['date']=='09-09']; sep[0]['period']='morning'; sep[0]['date_correction']='inferred from chronological order; original heading retained; historical edition not checked'
report=dict(entries=len(E),reference_groups=sum(len(e['references']) for e in E),pending=pending,changed_entries=len(changes),date_correction=sep[0]['date_correction'],scope='targeted manual English excerpt and Chinese verse comparison; not full KJV matching or licensing review')
(p/'daily-light-round4.json').write_text(json.dumps(dict(report=report,entries=E),ensure_ascii=False,indent=2)); (p/'daily-light-round4-audit.json').write_text(json.dumps(dict(report=report,changes=changes),ensure_ascii=False,indent=2)); print(report)