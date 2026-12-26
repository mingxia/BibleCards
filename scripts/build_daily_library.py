"""Build the reviewed Daily Light reference mapping; never copy verse text.
The source archive and Chinese edition are pinned. No network needed.
"""
from __future__ import annotations
import argparse, calendar, collections, hashlib, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('research/daily-light/daily-light-round4.json')
AUDIT = Path('research/daily-light/daily-light-round4-audit.json')
BIBLE = Path('public/data/bible-cards.json')
OUTPUT = Path('public/data/daily.json')
PROVENANCE = Path('research/daily-light/daily-library-v1-provenance.json')
PINS = {SOURCE:'683a2bdfea1f80c733d65fc0044f4bbdd8a6f984',AUDIT:'b314f9b7a523f858a22147d56ac001d1da0c34ab',BIBLE:'e141ecda73b9df7663d454e676223d609f24d6d7'}
# Explicit adjudications. Do not silently expand any other boundary.
# (month-day, period, zero-based original group index): (book, chapter, requested, row, combined label).
EXCEPTIONS = {
 ('01-23','evening',2):('ISA',4,[4],[9045,0],'3-4'),
 ('01-29','evening',2):('PSA',92,[1,2],[8174,1],'2-3'),
 ('02-11','morning',7):('ISA',65,[6],[9771,0],'6-7'),
 ('04-22','evening',3):('PSA',49,[6,7,8],[7844,0],'8-9'),
 ('05-31','morning',1):('HOS',12,[3,4],[11880,0],'4-5'),
 ('06-17','evening',4):('PSA',63,[3,4,5],[7939,0],'5-6'),
}
# Replay the archived fourth-round correction decisions exactly. The 14
# content corrections are separately evidenced in the pinned audit; the
# remaining changes are lexical/OCR normalization, not additional decisions.
RAW_CORRECTIONS = {
 ('02-04','evening'):('Rom . 14:30','Rom . 14:13'),
 ('03-03','evening'):('Mark 25:21','Matt . 25:21'),
 ('03-26','morning'):('MATT . 23:14,13','MATT . 25:14,15'),
 ('04-01','morning'):('II Cor . 6:10;7,4','II Cor . 6:10. II Cor . 7:4'),
 ('04-16','morning'):('PSA . 31:32','PSA . 31:22'),
 ('04-18','morning'):('Phi . 2:57','Phi . 2:5-7'),
 ('07-09','morning'):('Col . 3:27','Gal . 3:27'),
 ('08-08','evening'):('Eze . 6:27,37','Eze . 36:27,37'),
 ('08-15','evening'):('II Cor . 6:17,l5','II Cor . 6:17,18'),
 ('08-21','evening'):('Psa . 28:26','Prov . 28:26'),
 ('08-22','evening'):('I Cor . 1:33','I Cor . 1:30'),
 ('10-01','evening'):('Matt . 4:28','Mark 4:28'),
 ('10-25','morning'):('Mark 18:19,20','Matt . 18:19,20'),
 ('10-26','evening'):('Gal . 5:24-27','Gal . 5:24-26'),
}
ALIASES = dict(x.split(':') for x in (
 'acts:ACT amos:AMO col:COL dan:DAN deut:DEU eccl:ECC eph:EPH esth:EST exo:EXO eze:EZK ezek:EZK ezra:EZR gal:GAL gen:GEN hab:HAB hag:HAG heb:HEB hos:HOS isa:ISA james:JAS jas:JAS jer:JER job:JOB joel:JOL john:JHN jon:JON josh:JOS jude:JUD judg:JDG lam:LAM lev:LEV luke:LUK mal:MAL mark:MRK matt:MAT mic:MIC nah:NAM neh:NEH num:NUM phi:PHP phil:PHP prov:PRO psa:PSA rev:REV rom:ROM ruth:RUT song:SNG tit:TIT zech:ZEC zeph:ZEP'
).split())
NUMBERED = dict(x.split(':') for x in 'chr:CH cor:CO john:JN kgs:KI pet:PE sam:SA thes:TH tim:TI'.split())
REF_PATTERN = re.compile(r'(?<![A-Za-z0-9])(?:(III|II|I|[123])\s+)?([A-Za-z]+)\s*\.?\s*(\d+)\s*:\s*(\d+(?:\s*[-,]\s*\d+)*)', re.I)

def require(condition,message):
    if not condition: raise ValueError(message)

def blob(data): return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def compact(obj): return json.dumps(obj,ensure_ascii=False,separators=(',',':')).encode()
def expand(label):
    result=[]
    for p in re.split(r'[,，、]',label):
        m=re.fullmatch(r'(\d+)(?:\s*[-–—]\s*(\d+))?',p.strip())
        require(m is not None,f'Invalid verse label: {label}')
        a,z=int(m[1]),int(m[2] or m[1])
        require(0<a<=z and z-a<200,f'Invalid verse range: {label}')
        result.extend(range(a,z+1))
    return result

def replay_raw_reference(raw,key):
    """Reproduce the documented normalization from the original raw string."""
    if key in RAW_CORRECTIONS:
        old,new=RAW_CORRECTIONS[key]
        require(raw.count(old)==1,f'Historical correction does not match raw source: {key}')
        raw=raw.replace(old,new)
    raw=re.sub(r'\bCo1\s*\.', 'Col .',raw,flags=re.I)
    raw=re.sub(r'(?<=[:,-])l(?=\d|\b)|\bl(?=\d+\s*:)', '1',raw)
    raw=re.sub(r'(?<=\d)l(?=\d)|\bl(?=\s*:)', '1',raw)
    raw=raw.replace('8:.28','8:28')
    raw=re.sub(r'\b((?:II|III)\s+John|Jude)\s+(?=\d+(?:[,.-]|$))(?!\d+\s*:)',r'\1 1:',raw,flags=re.I)
    raw=re.sub(r'\s*\(marg\.\)', '',raw)
    raw=re.sub('[‑–—−]','-',raw)
    raw=re.sub(r'(?<=\d)\s*\.\s*(?=\d)',':',raw)
    return re.sub(r'(?<=\d)-l(?=\d)','-1',raw)

def parse_normalized(raw):
    refs=[];pos=0
    for m in REF_PATTERN.finditer(raw):
        require(not re.search(r'[A-Za-z0-9]',raw[pos:m.start()]),f'Unparsed source reference gap: {raw[pos:m.start()]}')
        pre,book,chapter,verses=m.groups();book=book.lower()
        if pre:
            num={'i':'1','ii':'2','iii':'3'}.get(pre.lower(),pre)
            require(book in NUMBERED,f'Unknown numbered book: {book}')
            code=num+NUMBERED[book]
        else:
            require(book in ALIASES,f'Unknown book: {book}')
            code=ALIASES[book]
        refs.append((code,int(chapter),expand(verses)))
        pos=m.end()
    require(refs and not re.search(r'[A-Za-z0-9]',raw[pos:]),f'Unparsed source trailing reference: {raw[pos:]}')
    return refs

def build(root=ROOT):
    inputs={}
    for path,pinned in PINS.items():
        data=(root/path).read_bytes()
        require(blob(data)==pinned,f'Pinned input changed: {path}')
        inputs[path]=json.loads(data)
    s,a,b=inputs[SOURCE],inputs[AUDIT],inputs[BIBLE]
    require(s['report']==a['report'] and not s['report']['pending'],'Previous review not complete')
    original_entries=s['entries'];keys=[(e['date'],e['period']) for e in original_entries]
    expected=[(f'{m:02}-{d:02}',period) for m in range(1,13) for d in range(1,calendar.monthrange(2000,m)[1]+1) for period in ('morning','evening')]
    require(keys==expected,'Incorrect annual calendar or source order')
    source_by_key=dict(zip(keys,original_entries))
    changes={(x['date'],x['period']):x for x in a['changes']}
    require(len(changes)==33 and len(a['changes'])==33,'Historical review count changed')
    for key,c in changes.items():
        e=source_by_key[key]
        require(c['original']==e['raw_reference'] and c['normalized']==e['normalized_reference'] and c['english_body'],f'Historical decision missing evidence: {key}')
    require(set(RAW_CORRECTIONS)<=set(changes),'Specific source corrections lack historical audit entries')
    require(all(changes[k].get('english_evidence') for k in RAW_CORRECTIONS),'Specific source corrections lack English evidence')
    index={};labels={}
    for i,c in enumerate(b['cards']):
        code,chapter=b['books'][c[0]][0],c[1]
        for j,(label,_) in enumerate(c[7]):
            row=(i,j);vs=expand(label);labels[row]=(label,vs)
            for v in vs:
                key=(code,chapter,v)
                require(key not in index,f'Ambiguous Chinese verse row: {key}')
                index[key]=row
    entries=[];stats=collections.Counter();ex=[];repeats=[];nonascending=[];heading=[];seen_ex=set()
    for e in original_entries:
        date,period=e['date'],e['period'];month,day=map(int,date.split('-'))
        p,m=period.upper(),calendar.month_name[month].upper()
        if e['source_heading'].upper().strip('. ') not in (f'{p} {m} {day}',f'{m} {day} {p}'):
            require((date,period,e['source_heading'])==('09-09','morning','EVENING SEPTEMBER 9'),'Unexpected source heading discrepancy')
            heading.append({'date':date,'period':period,'sourceHeading':e['source_heading'],'sourceFile':e['source_file'],'sourceParagraph':e['source_paragraph'],'decision':'correct-period-confirmed-by-source-order-and-saved-historical-edition','historicalEvidence':'dailylightondail00lond.epub EPUB/page_263.html, SEPTEMBER 9; same opening Luke 1:53'})
        replayed=replay_raw_reference(e['raw_reference'],(date,period))
        require(replayed==e['normalized_reference'],f'Raw-to-normalized source replay mismatch: {date} {period}')
        refs=e['references'];parsed=parse_normalized(replayed)
        require(not e['unparsed'] and all(not r['missing'] for r in refs),f'Unresolved source entry: {date} {period}')
        require(parsed==[(r['book'],r['chapter'],r['verses']) for r in refs],f'Independent parsing mismatch: {date} {period}')
        groups=[];seen=set()
        for k,r in enumerate(refs):
            code,ch,verses=r['book'],r['chapter'],r['verses'];key=(date,period,k)
            require(verses and len(set(verses))==len(verses),f'Repeated verse within a reference group: {key}')
            if verses!=sorted(verses):nonascending.append({'date':date,'period':period,'groupIndex':k,'reference':r['raw'],'verses':verses})
            rows=[]
            for v in verses:
                require((code,ch,v) in index,f'Unmapped source verse: {key} {v}')
                row=index[code,ch,v]
                # A combined verse row can represent adjacent requested verse labels.
                # Do not repeat the same indivisible source line within one group.
                if row not in rows:rows.append(row)
            group={'book':code,'chapter':ch,'verses':verses,'rows':[list(x) for x in rows]}
            boundary=[]
            for row in rows:
                label,row_verses=labels[row]
                additional=[v for v in row_verses if v not in verses]
                if additional:
                    require(key in EXCEPTIONS and EXCEPTIONS[key]==(code,ch,verses,list(row),label),f'Unadjudicated combined verse boundary: {key}')
                    seen_ex.add(key)
                    decision={'row':list(row),'label':label,'additionalVerses':additional}
                    boundary.append(decision)
                    ex.append({'date':date,'period':period,'groupIndex':k,'reference':r['raw'],'requestedVerses':verses,**decision,'decision':'preserve-indivisible-verified-chinese-row-and-disclose'})
                if row in seen:
                    repeats.append({'date':date,'period':period,'groupIndex':k,'row':list(row),'reference':r['raw'],'decision':'preserve-source-reference-order'})
            if boundary:group['combinedBoundaries']=boundary
            groups.append(group);seen.update(rows)
            stats['referenceGroups']+=1;stats['verseReferences']+=len(verses);stats['orderedRows']+=len(rows)
        stats['uniqueRowsPerEntry']+=len(seen)
        entries.append({'date':date,'period':period,'groups':groups})
    require(seen_ex==set(EXCEPTIONS),'Combined-boundary decision count changed')
    stats.update(entries=len(entries),repeatedRowsAcrossGroups=len(repeats),nonAscendingGroups=len(nonascending),combinedBoundaryExceptions=len(ex),headingCorrections=len(heading),historicalReviewedEntries=len(changes))
    counts={'entries':732,'referenceGroups':5712,'verseReferences':7731,'orderedRows':7728,'uniqueRowsPerEntry':7710,'repeatedRowsAcrossGroups':18,'nonAscendingGroups':22,'combinedBoundaryExceptions':6,'headingCorrections':1,'historicalReviewedEntries':33}
    require(dict(stats)==counts,f'Unexpected verified counts: {dict(stats)}')
    runtime={'schemaVersion':1,'libraryId':'biblecards-daily-light-v1','status':'reviewed-reference-mapping','source':'Daily Light on the Daily Path','localization':{'language':'zh-Hans','editionId':'cmn-cu89s','bibleBlobSha':PINS[BIBLE]},'sourceBlobSha':PINS[SOURCE],'sourceReviewBlobSha':PINS[AUDIT],'counts':counts,'entries':entries}
    provenance={'status':'reviewed-reference-mapping','scope':'All archived raw references replayed through documented fourth-round corrections, independently parsed and mapped in source order; full Chinese verse rows, not English excerpt-level translation','rawNormalizationReplay':{'entries':732,'specificHistoricalCorrections':len(RAW_CORRECTIONS),'mismatches':0},'inputs':{str(k):v for k,v in PINS.items()},'counts':counts,'runtimeBlobSha':blob(compact(runtime)),'approvedExceptions':ex,'preservedRepeatedRows':repeats,'preservedNonAscendingGroups':nonascending,'headingCorrections':heading,'historicalReviewedEntries':[{'date':k[0],'period':k[1]} for k in changes]}
    return runtime,provenance

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--check',action='store_true');parser.add_argument('--root',type=Path,default=ROOT);opt=parser.parse_args()
    runtime,provenance=build(opt.root)
    for path,data in ((OUTPUT,compact(runtime)),(PROVENANCE,json.dumps(provenance,ensure_ascii=False,indent=2).encode()+b'\n')):
        dest=opt.root/path
        if opt.check: require(dest.read_bytes()==data,f'Non-reproducible generated file: {path}')
        else:dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
    print(json.dumps({'status':'passed','counts':runtime['counts'],'runtimeBlobSha':provenance['runtimeBlobSha']},ensure_ascii=False))
if __name__=='__main__':main()
