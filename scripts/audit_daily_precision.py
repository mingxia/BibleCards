"""Compare daily source references with the indexed Chinese Bible rows.

This diagnostic checks existing whole-card runtime records; it does not
re-adjudicate source references. The daily-library work must replace this
legacy-format check when its exact runtime format is introduced.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / 'public/data'

def git_blob(path):
    b = path.read_bytes()
    return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()

def audit():
    b = json.loads((ROOT/'bible-cards.json').read_text())
    daily = json.loads((ROOT/'daily.json').read_text())
    index = defaultdict(list)
    bounds = {}
    for card_id,c in enumerate(b['cards']):
        for row_index,(label,_) in enumerate(c[7]):
            keys = set()
            for part in re.split(r'[,，、]',label):
                match = re.fullmatch(r'(\d+)(?:\s*[-–—]\s*(\d+))?',part.strip())
                if not match:
                    raise ValueError(f'Unrecognized verse label: {card_id}/{row_index} {label}')
                a,z = int(match[1]),int(match[2] or match[1])
                keys.update((b['books'][c[0]][0],c[1],v) for v in range(a,z+1))
            row = (card_id,row_index)
            bounds[row] = keys
            for k in keys: index[k].append(row)
    summary = {'entries':len(daily),'referenceGroups':0,'verseReferences':0,'expectedRows':0,
               'displayedRows':0,'extraRows':0,'missingRows':0,'entriesWithExtraRows':0,
               'unmappedVerseReferences':0,'compoundBoundaryConflicts':0}
    entries, conflicts, unmapped = [], [], []
    for e in daily:
        target,displayed = set(),set()
        date,period=e['date'],e['period']
        for ref_index,r in enumerate(e['references']):
            summary['referenceGroups']+=1
            summary['verseReferences']+=len(r['verses'])
            keys={(r['book'],r['chapter'],v) for v in r['verses']}
            rows=set()
            for k in keys:
                if not index[k]:
                    unmapped.append({'date':date,'period':period,'raw':r['raw'],'verse':k[2]})
                rows.update(index[k])
            for row in sorted(rows):
                if bounds[row]-keys:
                    conflicts.append({'date':date,'period':period,'referenceIndex':ref_index,'raw':r['raw'],
                                      'cardId':row[0],'rowIndex':row[1],'verseLabel':b['cards'][row[0]][7][row[1]][0],
                                      'additionalVerses':[k[2] for k in sorted(bounds[row]-keys)]})
            target.update(rows)
        for i in e['cardIds']:
            displayed.update((i,j) for j in range(len(b['cards'][i][7])))
        extra,missing=displayed-target,target-displayed
        summary['expectedRows']+=len(target);summary['displayedRows']+=len(displayed)
        summary['extraRows']+=len(extra);summary['missingRows']+=len(missing)
        summary['entriesWithExtraRows']+=bool(extra)
        if extra or missing:
            entries.append({'date':date,'period':period,'expectedRows':len(target),'displayedRows':len(displayed),
                            'extraRows':len(extra),'missingRows':len(missing)})
    summary['compoundBoundaryConflicts']=len(conflicts)
    summary['unmappedVerseReferences']=len(unmapped)
    return {'status':'blocked' if any(summary[k] for k in ['extraRows','missingRows','compoundBoundaryConflicts','unmappedVerseReferences']) else 'passed',
            'bibleBlobSha':git_blob(ROOT/'bible-cards.json'),'dailyBlobSha':git_blob(ROOT/'daily.json'),
            'summary':summary,'compoundBoundaryConflicts':conflicts,'unmappedVerseReferences':unmapped,'affectedEntries':entries}

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--report',type=Path,help='Write complete per-entry audit JSON')
    parser.add_argument('--require-exact',action='store_true',help='Fail when any precision issue remains')
    args=parser.parse_args()
    result=audit()
    if args.report:args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='affectedEntries'},ensure_ascii=False,indent=2))
    if args.require_exact and result['status']!='passed':raise SystemExit(1)
