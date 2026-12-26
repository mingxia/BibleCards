#!/usr/bin/env python3
"""Convert verified BibleCards legacy archives into the v8 app data layout.
Run with --source /path/to/legacy-assets. Never replace original archives.
"""
import argparse, json, shutil
from pathlib import Path
from audit_bible_text import load_source, analyze, sha256

# The exact original cmn-cu89s archive used for the verified Chinese data.
# A source-edition update requires an explicit new integrity audit.
VERIFIED_USFM_SHA256 = '28a26d8503e9622d96260557eb77e4751de57f542098e4c2df0b20e5a96fd92f'

def load(p):
    with p.open(encoding='utf8') as f:return json.load(f)
def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf8')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]);parser.add_argument('--usfm',type=Path,help='Original verified cmn-cu89s_usfm.zip (defaults to <source>/cmn-cu89s_usfm.zip)');o=parser.parse_args();src=o.source;root=o.output
    usfm=o.usfm or (src/'cmn-cu89s_usfm.zip')
    if not usfm.is_file():raise FileNotFoundError('必须提供经核验的原始 cmn-cu89s_usfm.zip；拒绝重建未经全文比对的圣经数据')
    if sha256(usfm)!=VERIFIED_USFM_SHA256:raise ValueError('USFM archive hash differs from the verified source; audit the new edition before rebuilding')
    source_rows,source_positions,source_books,source_chapters,_=load_source(usfm)
    from bs4 import BeautifulSoup
    htmls=list(src.glob('听读圣经-V6.7-*.html'))
    if not htmls:raise FileNotFoundError('缺少 V6.7 中文圣经源 HTML')
    soup=BeautifulSoup(htmls[0].read_text(encoding='utf8'),'html.parser')
    bible=json.loads(soup.select_one('#bibleData').string)
    assert len(bible['books'])==66 and len(bible['cards'])==16255
    # Legacy HTML may contain truncated verse tails. Verify against the pinned USFM
    # before writing any runtime data, then restore only proven missing suffixes.
    before,differences=analyze(bible,source_rows,source_positions,source_books,source_chapters)
    if any(before[k] for k in ('missingRows','extraRows','duplicateRows')) or not before['verseOrderMatches'] or not before['bookOrderMatches']:
        raise ValueError('Legacy Bible labels/order differ from original USFM; refuse to rebuild')
    for d in differences:
        if d['kind']!='missing_suffix':raise ValueError('Unexpected verse text discrepancy; refuse automatic repair')
        row=bible['cards'][d['cardId']][7][d['rowIndex']]
        if row!=[d['verseLabel'],d['oldText']]:raise ValueError('Mapped row identity changed')
        row[1]=d['sourceText']
    after,unresolved=analyze(bible,source_rows,source_positions,source_books,source_chapters)
    if unresolved or not after['verseOrderMatches'] or not after['bookOrderMatches']:
        raise ValueError('Source text reconciliation failed; no runtime data written')
    print(json.dumps({'bible_text_repaired_rows':len(differences),'bible_text_differences':after['nonWhitespaceDifferenceRows']},ensure_ascii=False))
    # The reviewed topic library binds exact verse-row addresses to a verified
    # Bible blob. Legacy rebuilds must never silently invalidate that binding.
    topic_library=root/'public/data/topic-library.json'
    if topic_library.exists():
        from build_topic_library import git_blob_sha, VERIFIED_BIBLE_BLOB
        pinned=load(topic_library)['localization']['bibleBlobSha']
        candidate=json.dumps(bible,ensure_ascii=False,separators=(',',':')).encode('utf8')
        if pinned!=VERIFIED_BIBLE_BLOB or git_blob_sha(candidate)!=pinned:
            raise ValueError('Rebuilt Bible would invalidate reviewed topic library; no runtime data written')
    from build_daily_library import PINS, SOURCE, AUDIT, blob
    for path,name in ((SOURCE,'daily-light-round4.json'),(AUDIT,'daily-light-round4-audit.json')):
        if blob((src/name).read_bytes())!=PINS[path]:
            raise ValueError('Daily Light source differs from the reviewed archive; audit before rebuilding')
    save(root/'public/data/bible-cards.json',bible)
    # Research is intentionally separate from the shipped PWA. Preserve all originals, audits and scripts.
    for name,out in [('nave-round10.json','nave/nave-round10.json'),('nave-round10-audit.json','nave/nave-round10-audit.json'),('nave-round11-review.json','nave/nave-round11-review.json'),('nave-round11.py','nave/nave-round11.py'),('clarke-round6.json','clarke/clarke-round6.json'),('clarke-round6-audit.json','clarke/clarke-round6-audit.json'),('daily-light-round4.json','daily-light/daily-light-round4.json'),('daily-light-round4-audit.json','daily-light/daily-light-round4-audit.json')]:
        dest=root/'research'/out;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src/name,dest)
    for name in ['navestopicalbibl00nave.epub','collectionofprom00clar.epub','dailylightondail00lond.epub','bible-topics-dataset-main.zip','MORNING JANUARY 1.html','MORNING JULY 1.html','PRECIOUS BIBLE PROMISES; compiled by Samuel Clarke, D.D. (1675-1729).html']:
        p=src/name
        if p.exists():shutil.copy2(p,root/'research/sources'/p.name)
    (root/'research/sources').joinpath('ORIGIN.md').write_text('Original source files are kept for reproducibility. Check source-specific rights before public distribution.\n',encoding='utf8')
    from build_daily_library import build, compact, OUTPUT, PROVENANCE
    runtime, provenance = build(root)
    (root/OUTPUT).write_bytes(compact(runtime))
    (root/PROVENANCE).write_bytes(json.dumps(provenance,ensure_ascii=False,indent=2).encode()+b'\n')
    print(json.dumps({'bible_books':len(bible['books']),'bible_cards':len(bible['cards']),'daily_entries':runtime['counts']['entries'],'unmapped_daily_verse_refs':0},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
