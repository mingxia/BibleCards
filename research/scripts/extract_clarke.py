from pathlib import Path
from bs4 import BeautifulSoup
import re,json,collections
root=Path(__file__).parent
p=next(root.glob('PRECIOUS*html')); s=BeautifulSoup(p.read_bytes(),'lxml')
b=json.loads(BeautifulSoup(next(root.glob('*V6.7*html')).read_text(),'html.parser').find(id='bibleData').string)
print(b['books'][:3]); print(b['books'][-5:])
lookup=collections.defaultdict(set)
for i,c,*rest in b['cards']:
 for v,t in rest[-1]:
  if re.fullmatch(r'\d+(?:-\d+)?',v):
   a,z=map(int,[v.split('-')[0],v.split('-')[-1]]); lookup[b['books'][i][0],c].update(range(a,z+1))
names='Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|1Samuel|2Samuel|1Kings|2Kings|1Chronicles|2Chronicles|Ezra|Nehemiah|Esther|Job|Psalm|Proverbs|Ecclesiastes|Song of Solomon|Isaiah|Jeremiah|Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|Romans|1Corinthians|2Corinthians|Galatians|Ephesians|Philippians|Colossians|1Thessalonians|2Thessalonians|1Timothy|2Timothy|Titus|Philemon|Hebrews|James|1Peter|2Peter|1John|2John|3John|Jude|Revelation'.split('|')
mp=dict(zip(names,[x[0] for x in b['books']])); mp['Psalms']=mp['Psalm']; pat=re.compile(r'('+'|'.join(sorted(mp,key=len,reverse=True))+r')\s+(\d+)(?::\s*(\d+(?:\s*[-,]\s*\d+)*))?$',re.I); mp={k.lower():v for k,v in mp.items()}
sections=[]; issues=[]; part=chapter=parent=None; cur=None; started=False
for x in s.find_all(['h1','h2','h3','p']):
 if x.find_parent('pre'): continue
 t=' '.join(x.stripped_strings)
 if x.name=='h1':
  if t.startswith('PART ONE'): started=True
  if started:
   part=t; chapter=parent=None; cur=None
   if t.startswith('PART THREE'):
    cur={'id':f'CL-{len(sections)+1:03d}','part':part,'chapter':None,'heading':'1. The enlargement of the church, and the spread of the Gospel and','heading_source':'table of contents (truncated in source)','parent_id':None,'paragraphs':[]}; sections.append(cur); parent=cur['id']
 elif not started: continue
 elif x.name=='h2':
  chapter=t; parent=None; cur=None
  if part=='CONCLUSION':
   cur={'id':f'CL-{len(sections)+1:03d}','part':part,'chapter':None,'heading':t,'parent_id':None,'paragraphs':[]}; sections.append(cur)
 elif x.name=='h3':
  ident=f'CL-{len(sections)+1:03d}'; numbered=bool(re.match(r'^\d+\.',t)); cur={'id':ident,'part':part,'chapter':chapter,'heading':t,'parent_id':None if numbered else parent,'paragraphs':[]}; sections.append(cur)
  if numbered: parent=ident
 elif x.name=='p' and t and cur is not None:
  rec={'text':t,'references':[]}; cur['paragraphs'].append(rec)
  for raw in re.findall(r'\(([^()]*)\)',t):
   if not re.search(r'\d',raw): continue
   m=pat.fullmatch(raw.strip())
   if not m: issues.append({'section':cur['id'],'raw':raw,'text':t,'type':'unparsed'}); continue
   book,ch,vs=m.groups(); code=mp[book.lower()]; ch=int(ch)
   if vs is None:
    if book.lower() in ['jude','2john','3john','philemon','obadiah']: vs=str(ch); ch=1
    else: issues.append({'section':cur['id'],'raw':raw,'text':t,'type':'unparsed'}); continue
   vv=[]
   for z in vs.split(','):
    a,e=map(int,[z.split('-')[0],z.split('-')[-1]]); vv.extend(range(a,e+1))
   missing=[v for v in vv if v not in lookup[code,ch]]; rec['references'].append({'raw':raw,'book':code,'chapter':ch,'verses':vv,'missing':missing})
   if missing or not vv: issues.append({'section':cur['id'],'raw':raw,'text':t,'type':'bounds','missing':missing})
  if not rec['references']: issues.append({'section':cur['id'],'text':t,'type':'no_parsed_reference'})
  if re.search(r'\)\.\s*(?:To the same purpose|See|Also see)',t,re.I): issues.append({'section':cur['id'],'text':t,'type':'possible_additional_reference'})
refs=[r for c in sections for p in c['paragraphs'] for r in p['references']]; report={'sections':len(sections),'parts':len(set(c['part'] for c in sections)),'chapters':len(set((c['part'],c['chapter']) for c in sections if c['chapter'])),'paragraphs':sum(len(c['paragraphs']) for c in sections),'references':len(refs),'valid_bounds':sum(bool(r['verses']) and not r['missing'] for r in refs),'empty_sections':sum(not c['paragraphs'] for c in sections),'issues':dict(collections.Counter(i['type'] for i in issues))}; print(report); print(issues[:8]);
for name,obj in [('clarke-round5.json',{'source':p.name,'report':report,'sections':sections}),('clarke-round5-issues.json',{'report':report,'issues':issues})]: (root/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2))