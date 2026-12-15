import json,re,zipfile,collections,pathlib
from bs4 import BeautifulSoup
root=pathlib.Path(__file__).parent
x=json.load(open(root/'nave-round8.json')); b=json.loads(BeautifulSoup(next(root.glob('*V6.7*html')).read_text(),'html.parser').find(id='bibleData').string)
lookup=collections.defaultdict(dict)
for i,c,*rest in b['cards']:
 for v,t in rest[-1]:
  m=re.fullmatch(r'(\d+)(?:-(\d+))?',str(v))
  if m:
   for k in range(int(m[1]),int(m[2] or m[1])+1):lookup[b['books'][i][0],c][k]=t
z=zipfile.ZipFile(root/'cmn-cu89s_usfm.zip'); notes={}; audit=[]
def norm(code,c,v,d=0,w=0):
 return {'book':code,'start':[c,v],'end':[d,w] if d else None,'kind':'verse_range' if d else 'verse' if v else 'chapter','status':'valid'}
def check(n):
 c,v=n['start']; d,w=n['end'] or (0,0); code=n['book'];return all(k in lookup[code,ch] for ch in range(c,(d or c)+1) for k in range((v or 1) if ch==c else 1,(w if d and ch==d else v if not d and v else max(lookup[code,ch],default=0))+1)) and all(lookup[code,ch] for ch in range(c,(d or c)+1))
issues={i['reference']['id']:i for i in json.load(open(root/'nave-round8-issues.json'))['issues']}
for t in x['topics']:
 for p in t['paragraphs']:
  for r in p['references']:
   n=r['normalized'];
   if n['status']=='valid':continue
   old=dict(n); i=issues[r['id']]; code=n['book']; c,v=n['start']; targets=[]; evidence=[]; status='unresolved'
   if code is None:
    m=re.search(r'(2Ch|2Ki) (\d+):(\d+)(?:([- ,])(\d+))?',p['text']); assert m
    a,bv=int(m[2]),int(m[3]); k={'2Ch':'2CH','2Ki':'2KI'}[m[1]]; targets=[norm(k,a,bv,a,int(m[5])) if m[4]=='-' else norm(k,a,bv)]
    if m[4]==',':targets.append(norm(k,a,int(m[5])))
    status='corrected_source_context'; evidence=[m[0]]
   elif code=='COL':
    targets=[norm('2CO',c,v)];status='corrected_source_context';evidence=['2Co explicitly present in source paragraph']
   elif code=='MRK' and c==18:
    targets=[norm('LUK',18,v)];status='candidate_only';evidence=[lookup['LUK',18][v]]
   elif code=='EXO' or code=='1CH':
    status='unresolved';evidence=['Source itself contains impossible reference; no unique correction established']
   else:
    for ch,k in i['missing']:
     s=z.read(next(a for a in z.namelist() if '-'+code+'cmn' in a)).decode(); parts=re.split(r'(?m)^\\c (\d+)',s); section=parts[parts.index(str(ch))+1]; m=re.search(r'\\\+?fv '+str(k)+r'\s*\\\+?fv\*\s*(?:\\ft\s*)?(.*?)\\f\*',section,re.S)
     if m:
      txt=re.sub(r'\\\+?\w+\*?\s*','',m[1]).strip();notes[f'{code}.{ch}.{k}']=txt;evidence.append(txt)
     elif (code,ch,k)==('JHN',7,53):evidence.append('USFM JHN 8:1 merges opening clause: '+lookup['JHN',8][1]);status='merged_verse_requires_review'
    if len(evidence)==len(i['missing']) and all(f'{code}.{ch}.{k}' in notes for ch,k in i['missing']):status='variant_footnote_available'
   assert all(check(a) for a in targets)
   r['review']={'status':status,'candidate_or_corrected_targets':targets,'evidence':evidence,'original_normalized':old}
   if status=='corrected_source_context':r['normalized']=targets[0];r['review']['additional_targets']=targets[1:]
   audit.append({'topic':t['topic'],'id':r['id'],'source':p['text'],'reference':r['passage'],**r['review']})
counts=dict(collections.Counter(a['status'] for a in audit)); x['round9']={'counts':counts,'variant_footnotes':notes,'policy':'Only source-context corrections applied. Footnotes separate; candidates not applied.'};
for name,obj in [('nave-round9.json',x),('nave-round9-audit.json',{'counts':counts,'variant_footnotes':notes,'issues':audit})]: (root/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
print(counts,len(notes));print([(a['reference'],a['status']) for a in audit if a['status'] in ('unresolved','candidate_only','merged_verse_requires_review')])