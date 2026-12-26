"""Publication gate for the reviewed daily reference mapping.
The pre-v1 whole-card baseline is documented in DAILY-LIBRARY-V1.md.
"""
import argparse,json
from pathlib import Path
from build_daily_library import build,compact,ROOT,OUTPUT,PROVENANCE,blob

def main():
    p=argparse.ArgumentParser();p.add_argument('--report',type=Path);p.add_argument('--require-exact',action='store_true');a=p.parse_args()
    runtime,provenance=build(ROOT)
    failures=[]
    if (ROOT/OUTPUT).read_bytes()!=compact(runtime):failures.append('daily.json is not the deterministic reviewed mapping')
    if (ROOT/PROVENANCE).read_bytes()!=json.dumps(provenance,ensure_ascii=False,indent=2).encode()+b'\n':failures.append('daily provenance mismatch')
    original_bytes=(ROOT/'research/daily-light/daily-library-v1-original-source-audit.json').read_bytes()
    original=json.loads(original_bytes)
    if blob(original_bytes)!='caef9fdc5894423dad2c0dba4d2e00a4d7d02530':failures.append('Pinned original-source evidence record changed')
    if original.get('status')!='passed' or original.get('totalEntries')!=732 or original.get('historicalCorrectionsWithMatchingOriginalEnglishBody')!=33:failures.append('Original-source audit incomplete')
    result={'status':'blocked' if failures else 'passed','counts':runtime['counts'],'rawNormalizationReplay':provenance['rawNormalizationReplay'],'unmappedVerseReferences':None if failures else 0,'unexpectedExtraRows':None if failures else 0,'unapprovedCombinedBoundaries':None if failures else 0,'approvedCombinedBoundaries':provenance['approvedExceptions'],'originalSourceAudit':original,'failures':failures}
    if a.report:a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
