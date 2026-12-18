"""Exact reviewed-passage mapping and release-data regression tests."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_topic_library import expected_mapping, row_bounds, generate, runtime_encoded, encoded, git_blob_sha


class BoundaryTests(unittest.TestCase):
    def test_partial_card_is_exact_slice(self):
        index = {('GEN', 1): [(1, 1, 0, 0), (2, 2, 0, 1), (3, 3, 0, 2)]}
        self.assertEqual(expected_mapping({'book': 'GEN', 'start': [1, 2], 'end': [1, 2]}, index),
                         {'slices': [{'cardId': 0, 'rowIndices': [1]}]})

    def test_combined_source_rows_are_not_split(self):
        index = {('GEN', 1): [(1, 2, 0, 0), (3, 3, 0, 1)]}
        self.assertEqual(row_bounds('1-2'), (1, 2))
        self.assertEqual(expected_mapping({'book': 'GEN', 'start': [1, 1], 'end': [1, 2]}, index),
                         {'slices': [{'cardId': 0, 'rowIndices': [0]}]})
        for sv, ev in [(2, 2), (1, 1), (2, 3)]:
            with self.subTest(sv=sv, ev=ev), self.assertRaisesRegex(ValueError, 'indivisible'):
                expected_mapping({'book': 'GEN', 'start': [1, sv], 'end': [1, ev]}, index)

    def test_missing_duplicate_out_of_order_and_invalid_labels_fail(self):
        ref = {'book': 'GEN', 'start': [1, 1], 'end': [1, 3]}
        for rows in [[(1, 1, 0, 0), (3, 3, 0, 1)],
                     [(1, 2, 0, 0), (2, 3, 0, 1)],
                     [(1, 1, 1, 0), (2, 3, 0, 1)]]:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                expected_mapping(ref, {('GEN', 1): rows})
        for label in ['2-1', '0', '1a', '1,3']:
            with self.subTest(label=label), self.assertRaises(ValueError):
                row_bounds(label)


class ReleaseDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bible_raw = (ROOT / 'public/data/bible-cards.json').read_bytes()
        cls.bible = json.loads(cls.bible_raw)
        cls.library_raw = (ROOT / 'public/data/topic-library.json').read_bytes()
        cls.library = json.loads(cls.library_raw)
        cls.provenance_raw = (ROOT / 'research/topics/generated/topic-library-v1-provenance.json').read_bytes()
        cls.provenance = json.loads(cls.provenance_raw)

    def test_reproducible_outputs(self):
        library, provenance = generate(ROOT)
        self.assertEqual(runtime_encoded(library), self.library_raw)
        self.assertEqual(encoded(provenance), self.provenance_raw)

    def test_linked_identity_and_counts(self):
        lib = self.library; zh = lib['localization']
        self.assertEqual(git_blob_sha(self.bible_raw), zh['bibleBlobSha'])
        self.assertEqual(hashlib.sha256(self.library_raw).hexdigest(), self.provenance['runtimeLibrarySha256'])
        self.assertEqual(lib['reviewDigestSha256'], self.provenance['reviewDigestSha256'])
        topics = lib['topics']; refs = lib['passages']
        self.assertEqual(len(topics), 37)
        self.assertEqual(len(refs), 620)
        self.assertEqual(set(zh['topicLabels']), {t['id'] for t in topics})
        self.assertEqual(set(zh['categoryLabels']), {t['categoryId'] for t in topics})
        self.assertEqual(set(zh['passageMappings']), {p['id'] for p in refs})
        relations = [(t['id'], pid) for t in topics for pid in t['passageIds']]
        self.assertEqual(len(relations), len(set(relations)))
        self.assertEqual(len(relations), 732)
        self.assertEqual({pid for _, pid in relations}, {p['id'] for p in refs})
        self.assertEqual({(r['topicId'], r['passageId']) for r in self.provenance['relations']}, set(relations))
        for rel in self.provenance['relations']:
            self.assertTrue(rel['reviewEvidence'])
            self.assertTrue(all(e['decision'] in ('approved', 'reuse_approved') for e in rel['reviewEvidence']))
            self.assertTrue(any(e['decision'] == 'approved' for e in rel['reviewEvidence']))

    def test_every_passage_renders_only_its_source_verse_rows(self):
        lib = self.library; cards = self.bible['cards']; books = self.bible['books']
        row_count = 0; partial_slices = 0
        for p in lib['passages']:
            ref = p['reference']; c, first = ref['start']; c2, last = ref['end']
            self.assertEqual(c, c2)
            covered = []
            previous = (-1, -1)
            for s in lib['localization']['passageMappings'][p['id']]['slices']:
                cid = s['cardId']; card = cards[cid]
                self.assertEqual(books[card[0]][0], ref['book']); self.assertEqual(card[1], c)
                partial_slices += len(s['rowIndices']) != len(card[7])
                for ri in s['rowIndices']:
                    self.assertGreater((cid, ri), previous); previous = (cid, ri)
                    label, verse_text = card[7][ri]
                    numbers = list(map(int, label.split('-')))
                    self.assertTrue(verse_text.strip())
                    covered.extend(range(numbers[0], numbers[-1] + 1)); row_count += 1
            self.assertEqual(covered, list(range(first, last + 1)), p['id'])
        self.assertEqual(row_count, 2850)
        self.assertEqual(partial_slices, 321)
        self.assertEqual(row_count, lib['counts']['passageVerseRowMappings'])
        self.assertEqual(partial_slices, lib['counts']['partialCardSlices'])


if __name__ == '__main__':
    unittest.main()
