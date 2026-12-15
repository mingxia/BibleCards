import json,re,glob,collections
from pathlib import Path
from bs4 import BeautifulSoup
root=Path(__file__).parent
src=json.loads((root/'daily-light-round2.json').read_text())['entries']
b=json.loads(BeautifulSoup(next(root.glob('*V6.7*html')).read_text(),'html.parser').find(id='bibleData').string)
lookup=collections.defaultdict(set)
for i,c,*rest in b['cards']:
 for v,t in rest[-1]:
  for part in v.split('-')[:1]:
   if part.isdigit():
    end=v.split('-')[-1]; lookup[(b['books'][i][0],c)].update(range(int(part),int(end)+1) if end.isdigit() else [int(part)])
alias='gen:GEN exo:EXO lev:LEV num:NUM deut:DEU josh:JOS judg:JDG ruth:RUT sam:SA kgs:KI chr:CH ezra:EZR neh:NEH esth:EST job:JOB psa:PSA prov:PRO eccl:ECC song:SNG isa:ISA jer:JER lam:LAM ezek:EZK eze:EZK dan:DAN hos:HOS joel:JOL amos:AMO jon:JON mic:MIC nah:NAM hab:HAB zeph:ZEP hag:HAG zech:ZEC mal:MAL matt:MAT mark:MRK luke:LUK john:JHN acts:ACT rom:ROM cor:CO gal:GAL eph:EPH phi:PHP phil:PHP col:COL thes:TH tim:TI tit:TIT heb:HEB jas:JAS james:JAS pet:PE jude:JUD rev:REV'
a=dict(x.split(':') for x in alias.split()); print(b['books'][-8:]); pat=re.compile(r'(?<![A-Za-z])(?:(III|II|I|[123])\s+)?('+ '|'.join(sorted(a,key=len,reverse=True))+r')\s*\.?\s*(\d+)\s*:\s*(\d+(?:\s*[-,]\s*\d+)*)',re.I)
issues=[]; out=[]; total=valid=0
for e in src:
 raw=e['raw_reference']; s=re.sub('[‑–—−]','-',raw); s=re.sub(r'(?<=\d)\s*\.\s*(?=\d)',':',s); s=re.sub(r'(?<=\d)l(?=\d)|\bl(?=\s*:)', '1',s); s=re.sub(r'\b(Jude)\s+(?=\d+(?:[,.-]|$))(?!\d+\s*:)',r'\1 1:',s,flags=re.I); refs=[]; gaps=[]; pos=0
 for m in pat.finditer(s):
  gap=s[pos:m.start()]; pos=m.end()
  if re.search(r'[A-Za-z0-9]',gap): gaps.append(gap)
  n,book,ch,vs=m.groups(); code=a[book.lower()]; code=({'I':'1','II':'2','III':'3'}.get(n.upper(),n)+code if n else code); code=code.replace('JHN','JN') if code[:1].isdigit() else code; ch=int(ch); vv=[]
  for p in vs.split(','):
   z=[int(x) for x in p.split('-')]; vv.extend(range(z[0],z[-1]+1))
  missing=[v for v in vv if v not in lookup[(code,ch)]]; total+=1; valid+=not missing and bool(vv)
  r={'raw':m.group(),'book':code,'chapter':ch,'verses':vv,'missing':missing}; refs.append(r)
  if missing or not vv: issues.append({'date':e['date'],'period':e['period'],'type':'verse_bounds','reference':r})
 if re.search(r'[A-Za-z0-9]',s[pos:]): gaps.append(s[pos:])
 if gaps or not refs: issues.append({'date':e['date'],'period':e['period'],'type':'unparsed','fragments':gaps,'raw':raw})
 out.append({**e,'references':refs,'unparsed':gaps})
report={'entries':len(out),'references':total,'valid_references':valid,'issues':issues,'date_issue':'09-09 duplicated evening; unresolved','validation_source':'V6.7 embedded Chinese Bible; verse existence only'}
(root/'daily-light-round3.json').write_text(json.dumps({'report':{k:v for k,v in report.items() if k!='issues'},'entries':out},ensure_ascii=False,indent=2));(root/'daily-light-round3-issues.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)); print(total,valid,len(issues)); print(json.dumps(issues[:35],ensure_ascii=False))