import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_daily_library import build,compact,parse_normalized,expand,PINS,blob,BIBLE,SOURCE,OUTPUT,PROVENANCE,EXCEPTIONS,replay_raw_reference,RAW_CORRECTIONS

class DailyLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime,cls.prov=build(ROOT)
        cls.bible=json.loads((ROOT/BIBLE).read_text())
        cls.original=json.loads((ROOT/SOURCE).read_text())['entries']
    def test_deterministic(self):
        self.assertEqual((ROOT/OUTPUT).read_bytes(),compact(self.runtime))
        self.assertEqual((ROOT/PROVENANCE).read_bytes(),json.dumps(self.prov,ensure_ascii=False,indent=2).encode()+b'\n')
        self.assertEqual(self.prov['runtimeBlobSha'],blob(compact(self.runtime)))
    def test_raw_reference_replay(self):
        self.assertEqual(len(RAW_CORRECTIONS),14)
        for original in self.original:
            key=(original['date'],original['period'])
            self.assertEqual(replay_raw_reference(original['raw_reference'],key),original['normalized_reference'],key)
        self.assertEqual(self.prov['rawNormalizationReplay'],{'entries':732,'specificHistoricalCorrections':14,'mismatches':0})
        with self.assertRaises(ValueError):
            replay_raw_reference('Rom . 14:13',('02-04','evening'))
    def test_all_source_references_book_chapter_order(self):
        for original,entry in zip(self.original,self.runtime['entries'],strict=True):
            self.assertEqual((entry['date'],entry['period']),(original['date'],original['period']))
            self.assertEqual(parse_normalized(original['normalized_reference']),[(g['book'],g['chapter'],g['verses']) for g in entry['groups']])
    def test_every_rendered_row_matches_requested_verse_order(self):
        idx={}
        for i,c in enumerate(self.bible['cards']):
            for j,(label,_) in enumerate(c[7]):
                for v in expand(label):idx[self.bible['books'][c[0]][0],c[1],v]=(i,j)
        count=0
        for e in self.runtime['entries']:
            for g in e['groups']:
                expected=list(dict.fromkeys(idx[g['book'],g['chapter'],v] for v in g['verses']))
                self.assertEqual(g['rows'],[list(r) for r in expected])
                count+=len(expected)
        self.assertEqual(count,7728)
    def test_combined_boundaries_and_explicit_non_contiguous(self):
        observed={}
        for e in self.runtime['entries']:
            for i,g in enumerate(e['groups']):
                for x in g.get('combinedBoundaries',[]):
                    observed[e['date'],e['period'],i]=(g['book'],g['chapter'],g['verses'],x['row'],x['label'])
        self.assertEqual(observed,EXCEPTIONS)
        self.assertEqual(len(self.prov['preservedNonAscendingGroups']),22)
        self.assertEqual(len(self.prov['preservedRepeatedRows']),18)
        self.assertEqual(self.prov['headingCorrections'][0]['date'],'09-09')
    def test_leap_day_and_no_legacy_whole_cards(self):
        self.assertEqual([e['period'] for e in self.runtime['entries'] if e['date']=='02-29'],['morning','evening'])
        self.assertTrue(all('cardIds' not in e for e in self.runtime['entries']))
    def test_source_parser_rejects_unparsed_unknown_or_descending_range(self):
        for raw in ('John 1:1 UNKNOWN','unknown 1:1','John 1:4-2'):
            with self.assertRaises(ValueError):parse_normalized(raw)
if __name__=='__main__':unittest.main()
