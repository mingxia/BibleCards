import json, pathlib, collections, re, zipfile
from bs4 import BeautifulSoup
p=pathlib.Path('/mnt/data'); d=json.load(open(p/'nave-round9(1).json')); a=json.load(open(p/'nave-round9-audit(1).json'))
b=json.loads(BeautifulSoup(next(p.glob('*V6.7*html')).read_text(),'html.parser').find(id='bibleData').string); lookup={}
for i,c,*rest in b['cards']:
 for v,t in rest[-1]:
  if str(v).isdigit():lookup[b['books'][i][0],c,int(v)]=t
z=zipfile.ZipFile(p/'navestopicalbibl00nave.epub')
def page(i):return ' '.join(BeautifulSoup(z.read(f'EPUB/page_{i}.html'),'html.parser').stripped_strings)
assert 'Ex. 3:19.' in page(882) and '20. And I will stretch' in page(882)
assert 'Luke 18:42.' in page(886) and '43. And immediately' in page(886)
assert '1 Chr. 23:3.' in page(897) and '27. For by' in page(897) and '30. And to stand' in page(897)
changes=[]
for t in d['topics']:
 for para in t['paragraphs']:
  for r in para['references']:
   n=r['normalized']; rid=r['id']; target=None; pg=None
   if rid=='m-p1329.2':target=('EXO',3,20);pg=882
   elif rid in ('m-p1329.60','m-p1329.61'):target=('LUK',18,n['start'][1]);pg=886
   elif para['id']=='m-p1879' and n['book']=='1CH' and n['start'][0]==22:target=('1CH',23,n['start'][1]);pg=897
   if target:
    assert target in lookup; new={'book':target[0],'start':list(target[1:]),'end':None,'kind':'verse','status':'valid'}; rec={'id':rid,'topic':t['topic'],'old':n,'new':new,'evidence':f'1903 EPUB page_{pg}.html','chinese':lookup[target]};r['normalized']=new;r['round10_review']=rec;changes.append(rec)
   elif rid in ('j-p820.1','n-p275.2'):
    text=lookup['JHN',8,1]; clause='于是各人都回家去了';assert text.startswith(clause); rec={'id':rid,'topic':t['topic'],'old':n,'status':'version_mapping','mapping':{'main_range':{'book':'JHN','start':n['start'],'end':[7,52]},'append_fragment':{'source':'JHN.8.1','text':clause,'display_reference':'JHN.7.53'}},'evidence':text};r['round10_review']=rec;changes.append(rec)
assert len(changes)==10, len(changes)
d['round10']={'changes':changes,'policy':'Preserve original labels; version mapping requires renderer support; footnotes remain separate; no exhaustive semantic audit.'};
for name,obj in [('nave-round10.json',d),('nave-round10-audit.json',{'changes':changes,'previous_audit_counts':a['counts'],'corrected':8,'version_mappings':2,'remaining_original_seven':0})]: (p/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
print([(x['id'],x.get('new'),x.get('status')) for x in changes])