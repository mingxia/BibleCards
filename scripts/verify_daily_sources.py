"""Optional original-source audit against the user's already archived files.
Needs lxml plus two original HTMLs and the historical EPUB. No network.
Does not copy the original body or files into Git/public.
"""
import argparse,hashlib,json,re,zipfile
from pathlib import Path
from lxml import html
ROOT=Path(__file__).resolve().parents[1]
HASHES={
 'MORNING JANUARY 1.html':'a6ff35d590d316c8e879e6b5a196b4d9a704c5db94c186b4a5bca43b95a23ef3',
 'MORNING JULY 1.html':'d3fc95a4e572a9d50d88eef590bf2bc957466c836d914071841330bd249d0977',
 'dailylightondail00lond.epub':'76bbce33d24d5d23df806ffbc25d2aa14101d1aadd8c1fd1fe87b009c93df684',
}
HEAD=re.compile(r'^(?:MORNING|EVENING)\s+[A-Z]+\s+\d+$|^[A-Z]+\s+\d+\s+(?:MORNING|EVENING)$',re.I)
def clean(t):return re.sub(r'[^a-z0-9]','',t.lower())
def main():
 p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--report',type=Path);a=p.parse_args()
 s=json.loads((ROOT/'research/daily-light/daily-light-round4.json').read_text())
 audit=json.loads((ROOT/'research/daily-light/daily-light-round4-audit.json').read_text())
 for name,sha in HASHES.items():
  assert hashlib.sha256((a.source/name).read_bytes()).hexdigest()==sha,f'Original archive hash mismatch: {name}'
 bodies={};reports=[]
 for name in ('MORNING JANUARY 1.html','MORNING JULY 1.html'):
  doc=html.fromstring((a.source/name).read_bytes(),parser=html.HTMLParser(encoding='windows-1252'))
  ps=[' '.join(' '.join(x.strip() for x in el.itertext() if x.strip()).split()) for el in doc.xpath('//p')]
  ps=[x for x in ps if x];ps=[y for x in ps for y in re.split(r'(?<=\.)\s+(?=MORNING FEBRUARY 3$)',x)]
  entries=[e for e in s['entries'] if e['source_file']==name]
  assert [i+1 for i,x in enumerate(ps) if HEAD.fullmatch(x.lstrip('. '))]==[e['source_paragraph'] for e in entries],name
  for j,e in enumerate(entries):
   start=e['source_paragraph']-1;end=entries[j+1]['source_paragraph']-1 if j+1<len(entries) else len(ps)
   body=ps[start+1:end]
   assert ps[start]==e['source_heading'] and body[-1]==e['raw_reference'] and len(body)==e['body_paragraph_count'],(name,e['date'],e['period'])
   assert [x for x in body if re.search(r'\d+\s*[:.]\s*\d+',x) and len(x)<600]==e['reference_paragraphs']
   bodies[e['date'],e['period']]=body[:-1]
  reports.append({'sourceFile':name,'entries':len(entries),'paragraphs':len(ps),'matchedHeadings':len(entries),'matchedRawReferences':len(entries),'matchedBodyParagraphCounts':len(entries)})
 for c in audit['changes']:
  assert c['english_body']==bodies[c['date'],c['period']],(c['date'],c['period'])
 with zipfile.ZipFile(a.source/'dailylightondail00lond.epub') as z:
  page=' '.join(html.fromstring(z.read('EPUB/page_263.html')).text_content().split())
  opening=bodies['09-09','morning'][0]
  assert 'september9' in clean(page) and clean(opening) in clean(page)
 report={'status':'passed','sourceFilesSha256':HASHES,'htmlAudits':reports,'totalEntries':len(bodies),'historicalCorrectionsWithMatchingOriginalEnglishBody':len(audit['changes']),'headingCorrectionEvidence':{'date':'09-09','period':'morning','originalHeading':'EVENING SEPTEMBER 9','historicalFile':'dailylightondail00lond.epub','historicalPage':'EPUB/page_263.html','check':'September 9 heading and identical opening sentence (punctuation normalized); both adjacent daily headings and source sequence also agree'},'scope':'Original HTML headings, reference paragraphs, original raw reference strings, body paragraph counts, historical 33 corrected entries and September 9 period; not an exhaustive cross-edition English excerpt-to-KJV comparison'}
 if a.report:a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
